/**
 * Public Zero-Login Relay Worker for BCAMLOARD/aniyomi-repo
 *
 * Allows any visitor on https://bcamloard.github.io/aniyomi-repo/ to submit a
 * website link without logging into GitHub. Keeps GITHUB_TOKEN secret on the server,
 * validates inputs, rate-limits per IP, and triggers GitHub Actions `repository_dispatch`.
 *
 * Required Cloudflare Worker Secret:
 *   GITHUB_TOKEN  (Fine-grained PAT with "Contents: Read & write" + "Actions: Read" on BCAMLOARD/aniyomi-repo)
 *
 * Optional Environment Vars (configured in wrangler.toml):
 *   GH_OWNER      (default: BCAMLOARD)
 *   GH_REPO       (default: aniyomi-repo)
 *   ALLOWED_ORIGIN (default: https://bcamloard.github.io)
 */

const ALLOWED_PRESETS = new Set([
  "auto",
  "madara",
  "mangathemesia",
  "wordpress_video",
  "rss_video",
  "rss_images",
  "directory",
  "custom",
]);

// Best-effort isolate-level rate limiter (5 requests per IP per hour)
const ipHits = new Map();
const MAX_HITS_PER_HOUR = 5;
const WINDOW_MS = 60 * 60 * 1000;

function checkRateLimit(ip) {
  const now = Date.now();
  const list = (ipHits.get(ip) || []).filter((ts) => now - ts < WINDOW_MS);
  if (list.length >= MAX_HITS_PER_HOUR) {
    ipHits.set(ip, list);
    return false;
  }
  list.push(now);
  ipHits.set(ip, list);
  return true;
}

function corsHeaders(request, env) {
  const origin = request.headers.get("Origin") || "";
  const allowed = env.ALLOWED_ORIGIN || "https://bcamloard.github.io";
  const allowOrigin =
    origin === allowed ||
    origin.startsWith("http://localhost:") ||
    origin.startsWith("http://127.0.0.1:")
      ? origin
      : allowed;

  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

function jsonResp(data, status, request, env) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      ...corsHeaders(request, env),
    },
  });
}

function isPrivateHost(host) {
  const h = (host || "").toLowerCase();
  return (
    !h ||
    !h.includes(".") ||
    h === "localhost" ||
    h.endsWith(".local") ||
    h.startsWith("127.") ||
    h.startsWith("10.") ||
    h.startsWith("192.168.") ||
    h.startsWith("169.254.") ||
    /^172\.(1[6-9]|2\d|3[01])\./.test(h)
  );
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const owner = env.GH_OWNER || "BCAMLOARD";
    const repo = env.GH_REPO || "aniyomi-repo";

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(request, env) });
    }

    if (url.pathname === "/api/health" && request.method === "GET") {
      return jsonResp({ ok: true, repo: `${owner}/${repo}` }, 200, request, env);
    }

    if (url.pathname === "/api/status" && request.method === "GET") {
      if (!env.GITHUB_TOKEN) {
        return jsonResp({ ok: false, error: "Server GITHUB_TOKEN not configured" }, 500, request, env);
      }
      const ghResp = await fetch(
        `https://api.github.com/repos/${owner}/${repo}/actions/runs?per_page=1`,
        {
          headers: {
            Accept: "application/vnd.github+json",
            Authorization: `Bearer ${env.GITHUB_TOKEN}`,
            "User-Agent": "aniyomi-public-relay",
          },
        }
      );
      if (!ghResp.ok) {
        return jsonResp({ ok: false, error: `GitHub API ${ghResp.status}` }, 502, request, env);
      }
      const data = await ghResp.json();
      const run = (data.workflow_runs && data.workflow_runs[0]) || null;
      return jsonResp(
        {
          ok: true,
          run: run
            ? {
                id: run.id,
                status: run.status,
                conclusion: run.conclusion,
                updated_at: run.updated_at,
                html_url: run.html_url,
              }
            : null,
        },
        200,
        request,
        env
      );
    }

    if (url.pathname === "/api/add-site" && request.method === "POST") {
      if (!env.GITHUB_TOKEN) {
        return jsonResp({ ok: false, error: "Relay GITHUB_TOKEN secret is not configured" }, 500, request, env);
      }

      const clientIp = request.headers.get("CF-Connecting-IP") || "unknown";
      if (!checkRateLimit(clientIp)) {
        return jsonResp(
          { ok: false, error: "Rate limit reached (max 5 submissions per hour). Please try again later." },
          429,
          request,
          env
        );
      }

      let body;
      try {
        body = await request.json();
      } catch (_) {
        return jsonResp({ ok: false, error: "Invalid JSON body" }, 400, request, env);
      }

      let siteUrl = String(body.site_url || body.baseUrl || "").trim().replace(/\/+$/, "");
      if (!siteUrl) {
        return jsonResp({ ok: false, error: "Missing website URL" }, 400, request, env);
      }
      if (!/^https?:\/\//i.test(siteUrl)) {
        siteUrl = "https://" + siteUrl;
      }

      let parsed;
      try {
        parsed = new URL(siteUrl);
      } catch (_) {
        return jsonResp({ ok: false, error: "Malformed website URL" }, 400, request, env);
      }

      if (!["http:", "https:"].includes(parsed.protocol) || isPrivateHost(parsed.hostname)) {
        return jsonResp({ ok: false, error: "Only public http/https website URLs are allowed" }, 400, request, env);
      }

      const siteType = String(body.site_type || body.type || "anime").trim().toLowerCase();
      if (siteType !== "anime" && siteType !== "manga") {
        return jsonResp({ ok: false, error: "site_type must be 'anime' or 'manga'" }, 400, request, env);
      }

      const preset = String(body.preset || "auto").trim().toLowerCase();
      const safePreset = ALLOWED_PRESETS.has(preset) ? preset : "auto";
      const safeLang = String(body.lang || "en").toLowerCase().replace(/[^a-z]/g, "").slice(0, 5) || "en";

      const payload = {
        site_url: `${parsed.protocol}//${parsed.host}`,
        site_type: siteType,
        site_name: String(body.site_name || body.name || "").trim().slice(0, 60),
        preset: safePreset,
        lang: safeLang,
        nsfw: Number(body.nsfw) ? 1 : 0,
        popularPath: String(body.popularPath || "").trim().slice(0, 200),
        latestPath: String(body.latestPath || "").trim().slice(0, 200),
        searchPath: String(body.searchPath || "").trim().slice(0, 200),
        itemSelector: String(body.itemSelector || "").trim().slice(0, 200),
        listSelector: String(body.listSelector || "").trim().slice(0, 200),
        mediaSelector: String(body.mediaSelector || "").trim().slice(0, 200),
      };

      const dispatchResp = await fetch(
        `https://api.github.com/repos/${owner}/${repo}/dispatches`,
        {
          method: "POST",
          headers: {
            Accept: "application/vnd.github+json",
            Authorization: `Bearer ${env.GITHUB_TOKEN}`,
            "User-Agent": "aniyomi-public-relay",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            event_type: "add-site",
            client_payload: payload,
          }),
        }
      );

      if (!dispatchResp.ok) {
        const errText = await dispatchResp.text();
        return jsonResp(
          { ok: false, error: `GitHub dispatch failed (${dispatchResp.status}): ${errText}` },
          502,
          request,
          env
        );
      }

      const pagesBase = `https://${owner.toLowerCase()}.github.io/${repo}`;
      return jsonResp(
        {
          ok: true,
          message: "Website queued! GitHub Actions is compiling the signed Aniyomi .apk and updating index.min.json (~1-2 min).",
          site: payload,
          repoUrls: {
            anime: `${pagesBase}/anime/index.min.json`,
            manga: `${pagesBase}/manga/index.min.json`,
          },
        },
        202,
        request,
        env
      );
    }

    return jsonResp({ ok: false, error: "Not found" }, 404, request, env);
  },
};
