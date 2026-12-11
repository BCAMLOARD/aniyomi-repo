(function () {
  // Set your deployed Cloudflare Worker or Oracle VM HTTPS relay URL here so ANY visitor can
  // paste a website link and build extensions for everyone with ZERO login!
  // Example: "https://aniyomi-repo-relay.your-subdomain.workers.dev"
  const DEFAULT_PUBLIC_RELAY_URL = "";

  const PRESETS = {
    anime: [
      { value: "auto", label: "Auto-Detect (HTML / WordPress / RSS)" },
      { value: "wordpress_video", label: "WordPress / AnimeStream Theme" },
      { value: "rss_video", label: "RSS / Atom Video Feed" },
      { value: "directory", label: "Open HTTP Media Directory" },
      { value: "custom", label: "Custom CSS Selectors" },
    ],
    manga: [
      { value: "auto", label: "Auto-Detect (Madara / MangaThemesia / HTML)" },
      { value: "madara", label: "WordPress Madara (Manhwa / Webtoon)" },
      { value: "mangathemesia", label: "MangaThemesia / MangaStream" },
      { value: "rss_images", label: "RSS / OPDS Comic Feed" },
      { value: "custom", label: "Custom CSS Selectors" },
    ],
  };

  const DEFAULT_DATA = {
    repoMeta: {
      owner: "BCAMLOARD",
      repo: "aniyomi-repo",
      animeRepoName: "BCAMLOARD Custom Anime Repo",
      mangaRepoName: "BCAMLOARD Custom Manga & Manhwa Repo",
      shortName: "BCAMLOARD",
    },
    sites: [
      {
        id: "customanimehub",
        name: "Custom Anime Website",
        type: "anime",
        baseUrl: "https://archive.org",
        lang: "en",
        versionCode: 1,
        nsfw: 0,
        preset: "auto",
      },
      {
        id: "custommangahub",
        name: "Custom Manhwa & Manga Website",
        type: "manga",
        baseUrl: "https://xkcd.com",
        lang: "en",
        versionCode: 1,
        nsfw: 0,
        preset: "auto",
      },
    ],
  };

  let state = JSON.parse(JSON.stringify(DEFAULT_DATA));
  let currentFileSha = null;

  const els = {
    banner: document.getElementById("statusBanner"),
    buildBadge: document.getElementById("buildBadge"),
    animeRepoUrl: document.getElementById("animeRepoUrl"),
    mangaRepoUrl: document.getElementById("mangaRepoUrl"),
    form: document.getElementById("addSiteForm"),
    siteUrl: document.getElementById("siteUrl"),
    siteType: document.getElementById("siteType"),
    siteName: document.getElementById("siteName"),
    sitePreset: document.getElementById("sitePreset"),
    siteLang: document.getElementById("siteLang"),
    siteNsfw: document.getElementById("siteNsfw"),
    popularPath: document.getElementById("popularPath"),
    latestPath: document.getElementById("latestPath"),
    searchPath: document.getElementById("searchPath"),
    itemSelector: document.getElementById("itemSelector"),
    listSelector: document.getElementById("listSelector"),
    listSelectorLabel: document.getElementById("listSelectorLabel"),
    mediaSelector: document.getElementById("mediaSelector"),
    mediaSelectorLabel: document.getElementById("mediaSelectorLabel"),
    copyJsonBtn: document.getElementById("copyJsonBtn"),
    issueSubmitLink: document.getElementById("issueSubmitLink"),
    ghOwner: document.getElementById("ghOwner"),
    ghRepo: document.getElementById("ghRepo"),
    relayUrl: document.getElementById("relayUrl"),
    ghToken: document.getElementById("ghToken"),
    saveGhConfigBtn: document.getElementById("saveGhConfigBtn"),
    tokenStateBadge: document.getElementById("tokenStateBadge"),
    siteCount: document.getElementById("siteCount"),
    sitesList: document.getElementById("sitesList"),
    refreshSitesBtn: document.getElementById("refreshSitesBtn"),
  };

  function showStatus(msg, level) {
    els.banner.textContent = msg;
    els.banner.className = "status-banner " + (level || "");
    els.banner.classList.remove("hidden");
  }

  function slugify(str) {
    let s = (str || "").toLowerCase().replace(/[^a-z0-9]/g, "");
    if (!s) s = "site";
    if (/^[0-9]/.test(s)) s = "s" + s;
    return s.slice(0, 32);
  }

  function deriveNameFromUrl(rawUrl) {
    try {
      const u = new URL(rawUrl.startsWith("http") ? rawUrl : "https://" + rawUrl);
      let host = u.hostname.replace(/^(www\.|m\.|ww\d+\.)/i, "");
      const core = host.split(".")[0] || "Custom Site";
      return core
        .replace(/[-_]+/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase());
    } catch (_) {
      return "";
    }
  }

  function detectRepoFromLocation() {
    const savedOwner = localStorage.getItem("aniyomi_gh_owner");
    const savedRepo = localStorage.getItem("aniyomi_gh_repo");
    const savedRelay = localStorage.getItem("aniyomi_relay_url");
    const savedToken = localStorage.getItem("aniyomi_gh_token") || "";

    let owner = savedOwner || "BCAMLOARD";
    let repo = savedRepo || "aniyomi-repo";

    if (!savedOwner && window.location.hostname.endsWith(".github.io")) {
      owner = window.location.hostname.replace(".github.io", "");
      const seg = window.location.pathname.split("/").filter(Boolean)[0];
      if (seg) repo = seg;
    }

    els.ghOwner.value = owner;
    els.ghRepo.value = repo;
    els.relayUrl.value = (savedRelay !== null ? savedRelay : DEFAULT_PUBLIC_RELAY_URL).replace(/\/+$/, "");
    els.ghToken.value = savedToken;
    updateTokenBadge();
    updateRepoUrls();
  }

  function activeRelayUrl() {
    return (els.relayUrl.value.trim() || DEFAULT_PUBLIC_RELAY_URL).replace(/\/+$/, "");
  }

  function updateTokenBadge() {
    const relay = activeRelayUrl();
    const hasToken = Boolean(els.ghToken.value.trim());
    if (relay) {
      els.tokenStateBadge.textContent = "Public Zero-Login Relay ✓";
      els.tokenStateBadge.className = "pill pill-ok";
    } else if (hasToken) {
      els.tokenStateBadge.textContent = "1-Click API Connected";
      els.tokenStateBadge.className = "pill pill-ok";
    } else {
      els.tokenStateBadge.textContent = "Setup Relay or Token";
      els.tokenStateBadge.className = "pill pill-neutral";
    }
  }

  function updateRepoUrls() {
    const owner = (els.ghOwner.value.trim() || "BCAMLOARD").toLowerCase();
    const repo = els.ghRepo.value.trim() || "aniyomi-repo";
    const base = `https://${owner}.github.io/${repo}`;
    els.animeRepoUrl.value = `${base}/anime/index.min.json`;
    els.mangaRepoUrl.value = `${base}/manga/index.min.json`;
    updateIssueLink();
  }

  function populatePresets() {
    const type = els.siteType.value;
    els.sitePreset.innerHTML = "";
    (PRESETS[type] || PRESETS.anime).forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.value;
      opt.textContent = p.label;
      els.sitePreset.appendChild(opt);
    });

    if (type === "anime") {
      els.listSelectorLabel.textContent = "Episode Link CSS Selector";
      els.mediaSelectorLabel.textContent = "Video / Iframe CSS Selector";
    } else {
      els.listSelectorLabel.textContent = "Chapter Link CSS Selector";
      els.mediaSelectorLabel.textContent = "Reader Image CSS Selector";
    }
    updateIssueLink();
  }

  function buildSiteObjectFromForm() {
    let rawUrl = els.siteUrl.value.trim().replace(/\/+$/, "");
    if (!rawUrl) return null;
    if (!/^https?:\/\//i.test(rawUrl)) rawUrl = "https://" + rawUrl;
    let baseUrl = rawUrl;
    try {
      const parsed = new URL(rawUrl);
      baseUrl = `${parsed.protocol}//${parsed.host}`;
    } catch (_) {}

    const type = els.siteType.value;
    const name = els.siteName.value.trim() || deriveNameFromUrl(baseUrl) || "Custom Site";
    const id = slugify(name);

    const entry = {
      id,
      name,
      type,
      baseUrl,
      lang: els.siteLang.value || "en",
      versionCode: 1,
      nsfw: Number(els.siteNsfw.value) || 0,
      preset: els.sitePreset.value || "auto",
      popularPath: els.popularPath.value.trim(),
      latestPath: els.latestPath.value.trim(),
      searchPath: els.searchPath.value.trim(),
      itemSelector: els.itemSelector.value.trim(),
      titleSelector: "",
      thumbSelector: "",
      nextPageSelector: "",
    };

    if (type === "anime") {
      entry.episodeSelector = els.listSelector.value.trim();
      entry.videoSelector = els.mediaSelector.value.trim();
    } else {
      entry.chapterSelector = els.listSelector.value.trim();
      entry.pageSelector = els.mediaSelector.value.trim();
    }
    return entry;
  }

  function updateIssueLink() {
    const owner = els.ghOwner.value.trim() || "BCAMLOARD";
    const repo = els.ghRepo.value.trim() || "aniyomi-repo";
    const urlVal = els.siteUrl.value.trim();
    const typeVal = els.siteType.value;
    const nameVal = els.siteName.value.trim() || deriveNameFromUrl(urlVal);
    const presetVal = els.sitePreset.value || "auto";

    const params = new URLSearchParams({
      template: "add-website.yml",
      title: `[ADD-SITE] ${typeVal.toUpperCase()}: ${nameVal || urlVal || "New Website"}`,
      site_url: urlVal,
      site_type: typeVal,
      site_name: nameVal,
      preset: presetVal,
    });
    els.issueSubmitLink.href = `https://github.com/${owner}/${repo}/issues/new?${params.toString()}`;
  }

  function renderSites() {
    const sites = state.sites || [];
    els.siteCount.textContent = String(sites.length);
    els.sitesList.innerHTML = "";

    if (!sites.length) {
      els.sitesList.innerHTML = `<div class="hint">No websites added yet. Paste a website link above to add your first source.</div>`;
      return;
    }

    sites.forEach((s, index) => {
      const row = document.createElement("div");
      row.className = "site-item";
      const isAnime = s.type === "anime";
      const verPrefix = isAnime ? "14" : "1.4";
      row.innerHTML = `
        <div class="site-meta">
          <div class="site-title">
            <span class="tag ${isAnime ? "tag-anime" : "tag-manga"}">${isAnime ? "ANIME" : "MANHWA / MANGA"}</span>
            <span></span>
          </div>
          <div class="site-sub"></div>
        </div>
        <div class="site-actions">
          <button type="button" class="btn btn-small" data-edit="${index}">Edit</button>
          <button type="button" class="btn btn-danger" data-delete="${index}">Remove</button>
        </div>
      `;
      row.querySelector(".site-title span:last-child").textContent = s.name;
      row.querySelector(".site-sub").textContent = `${s.baseUrl} • preset: ${s.preset || "auto"} • lang: ${s.lang || "en"} • v${verPrefix}.${s.versionCode || 1}`;
      els.sitesList.appendChild(row);
    });
  }

  async function loadSites() {
    const owner = els.ghOwner.value.trim();
    const repo = els.ghRepo.value.trim();
    const token = els.ghToken.value.trim();

    if (owner && repo && token) {
      try {
        const resp = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sites.json`, {
          headers: {
            Accept: "application/vnd.github+json",
            Authorization: `Bearer ${token}`,
          },
        });
        if (resp.ok) {
          const payload = await resp.json();
          currentFileSha = payload.sha;
          const decoded = JSON.parse(atob(payload.content.replace(/\n/g, "")));
          state = decoded;
          renderSites();
          return;
        }
      } catch (_) {}
    }

    try {
      const localResp = await fetch("./sites.json", { cache: "no-store" });
      if (localResp.ok) {
        state = await localResp.json();
      }
    } catch (_) {}
    renderSites();
  }

  async function pushSitesToGitHub(commitMessage) {
    const owner = els.ghOwner.value.trim();
    const repo = els.ghRepo.value.trim();
    const token = els.ghToken.value.trim();

    if (!token) {
      showStatus(
        "Website added to the list below! To auto-build on GitHub in 1 click, either add your GitHub Token under Connection Settings, click 'Submit via GitHub Issue (No Token)', or copy sites.json.",
        "warn"
      );
      return false;
    }

    els.buildBadge.textContent = "Saving...";
    try {
      if (!currentFileSha) {
        const getResp = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sites.json`, {
          headers: {
            Accept: "application/vnd.github+json",
            Authorization: `Bearer ${token}`,
          },
        });
        if (getResp.ok) {
          const info = await getResp.json();
          currentFileSha = info.sha;
        }
      }

      state.repoMeta = state.repoMeta || {};
      state.repoMeta.owner = owner;
      state.repoMeta.repo = repo;

      const jsonText = JSON.stringify(state, null, 2) + "\n";
      const encoded = btoa(unescape(encodeURIComponent(jsonText)));

      const putResp = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sites.json`, {
        method: "PUT",
        headers: {
          Accept: "application/vnd.github+json",
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: commitMessage,
          content: encoded,
          sha: currentFileSha || undefined,
        }),
      });

      if (!putResp.ok) {
        const errText = await putResp.text();
        throw new Error(`GitHub API ${putResp.status}: ${errText}`);
      }

      const result = await putResp.json();
      currentFileSha = result.content && result.content.sha;
      els.buildBadge.textContent = "Building APKs...";
      showStatus(
        "Saved to GitHub! GitHub Actions is now compiling your signed Aniyomi .apk extension and updating index.min.json (~1–2 min). Refresh Extensions in Aniyomi once complete.",
        "success"
      );
      pollLatestWorkflowRun(owner, repo, token);
      return true;
    } catch (err) {
      els.buildBadge.textContent = "Error";
      showStatus("Failed to push to GitHub API: " + err.message, "error");
      return false;
    }
  }

  async function pollLatestWorkflowRun(owner, repo, token) {
    for (let i = 0; i < 24; i++) {
      await new Promise((r) => setTimeout(r, 8000));
      try {
        const r = await fetch(`https://api.github.com/repos/${owner}/${repo}/actions/runs?per_page=1`, {
          headers: {
            Accept: "application/vnd.github+json",
            Authorization: `Bearer ${token}`,
          },
        });
        if (!r.ok) break;
        const data = await r.json();
        const run = data.workflow_runs && data.workflow_runs[0];
        if (!run) continue;
        if (run.status === "completed") {
          if (run.conclusion === "success") {
            els.buildBadge.textContent = "Published ✓";
            els.buildBadge.className = "pill pill-ok";
            showStatus(
              "Build complete! Pull-to-refresh Extensions inside Aniyomi to install or update your website extension.",
              "success"
            );
          } else {
            els.buildBadge.textContent = "Build " + run.conclusion;
            showStatus("Workflow finished with status: " + run.conclusion, "error");
          }
          break;
        } else {
          els.buildBadge.textContent = `Building (${run.status})...`;
        }
      } catch (_) {
        break;
      }
    }
  }

  function upsertSiteInState(entry) {
    state.sites = state.sites || [];
    const idx = state.sites.findIndex((s) => s.type === entry.type && s.id === entry.id);
    if (idx >= 0) {
      entry.versionCode = (Number(state.sites[idx].versionCode) || 1) + 1;
      state.sites[idx] = entry;
    } else {
      state.sites.push(entry);
    }
    renderSites();
  }

  // Event Listeners
  els.siteType.addEventListener("change", populatePresets);

  els.siteUrl.addEventListener("input", () => {
    if (!els.siteName.dataset.manual) {
      els.siteName.value = deriveNameFromUrl(els.siteUrl.value);
    }
    updateIssueLink();
  });

  els.siteName.addEventListener("input", () => {
    els.siteName.dataset.manual = els.siteName.value.trim() ? "1" : "";
    updateIssueLink();
  });

  els.sitePreset.addEventListener("change", updateIssueLink);

  async function submitViaPublicRelay(entry) {
    const relay = activeRelayUrl();
    if (!relay) return false;

    els.buildBadge.textContent = "Submitting...";
    try {
      const resp = await fetch(`${relay}/api/add-site`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          site_url: entry.baseUrl,
          site_type: entry.type,
          site_name: entry.name,
          preset: entry.preset,
          lang: entry.lang,
          nsfw: entry.nsfw,
          popularPath: entry.popularPath,
          latestPath: entry.latestPath,
          searchPath: entry.searchPath,
          itemSelector: entry.itemSelector,
          listSelector: entry.type === "anime" ? entry.episodeSelector : entry.chapterSelector,
          mediaSelector: entry.type === "anime" ? entry.videoSelector : entry.pageSelector,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || `Relay error ${resp.status}`);
      }
      els.buildBadge.textContent = "Building APKs...";
      showStatus(
        data.message || "Website queued! Compiling signed Aniyomi .apk and updating index.min.json for everyone (~1-2 min).",
        "success"
      );
      pollRelayBuildStatus(relay);
      return true;
    } catch (err) {
      els.buildBadge.textContent = "Error";
      showStatus("Public Relay error: " + err.message, "error");
      return false;
    }
  }

  async function pollRelayBuildStatus(relay) {
    for (let i = 0; i < 24; i++) {
      await new Promise((r) => setTimeout(r, 8000));
      try {
        const r = await fetch(`${relay}/api/status`, { cache: "no-store" });
        if (!r.ok) break;
        const data = await r.json();
        const run = data.run;
        if (!run) continue;
        if (run.status === "completed") {
          if (run.conclusion === "success") {
            els.buildBadge.textContent = "Published ✓";
            els.buildBadge.className = "pill pill-ok";
            showStatus(
              "Published for everyone! Pull-to-refresh Extensions inside Aniyomi to install or update the new website.",
              "success"
            );
            loadSites();
          } else {
            els.buildBadge.textContent = "Build " + run.conclusion;
            showStatus("Build finished with status: " + run.conclusion, "error");
          }
          break;
        } else {
          els.buildBadge.textContent = `Building (${run.status})...`;
        }
      } catch (_) {
        break;
      }
    }
  }

  els.form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const entry = buildSiteObjectFromForm();
    if (!entry) {
      showStatus("Please paste a valid website link first.", "error");
      return;
    }
    upsertSiteInState(entry);
    if (activeRelayUrl()) {
      await submitViaPublicRelay(entry);
    } else {
      await pushSitesToGitHub(`Add/update ${entry.type} site: ${entry.name}`);
    }
    els.form.reset();
    els.siteName.dataset.manual = "";
    populatePresets();
  });

  els.copyJsonBtn.addEventListener("click", async () => {
    const pending = buildSiteObjectFromForm();
    if (pending) upsertSiteInState(pending);
    const text = JSON.stringify(state, null, 2) + "\n";
    try {
      await navigator.clipboard.writeText(text);
      showStatus("Copied updated sites.json to clipboard!", "success");
    } catch (_) {
      showStatus("Clipboard unavailable in this view — use the 1-Click GitHub save or Issue button.", "warn");
    }
  });

  document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const input = document.getElementById(btn.dataset.copy);
      if (!input) return;
      input.select();
      try {
        await navigator.clipboard.writeText(input.value);
        showStatus(`Copied ${input.value} — paste it into Aniyomi → Settings → Browse → Extension repos!`, "success");
      } catch (_) {
        document.execCommand("copy");
        showStatus(`Selected ${input.value} — copy & paste it into Aniyomi!`, "success");
      }
    });
  });

  els.saveGhConfigBtn.addEventListener("click", () => {
    localStorage.setItem("aniyomi_gh_owner", els.ghOwner.value.trim() || "BCAMLOARD");
    localStorage.setItem("aniyomi_gh_repo", els.ghRepo.value.trim() || "aniyomi-repo");
    localStorage.setItem("aniyomi_relay_url", els.relayUrl.value.trim().replace(/\/+$/, ""));
    localStorage.setItem("aniyomi_gh_token", els.ghToken.value.trim());
    updateTokenBadge();
    updateRepoUrls();
    loadSites();
    showStatus("Saved connection settings locally in this browser.", "success");
  });

  els.sitesList.addEventListener("click", async (e) => {
    const editBtn = e.target.closest("[data-edit]");
    if (editBtn) {
      const s = state.sites[Number(editBtn.dataset.edit)];
      if (!s) return;
      els.siteType.value = s.type || "anime";
      populatePresets();
      els.siteUrl.value = s.baseUrl || "";
      els.siteName.value = s.name || "";
      els.siteName.dataset.manual = "1";
      els.sitePreset.value = s.preset || "auto";
      els.siteLang.value = s.lang || "en";
      els.siteNsfw.value = String(s.nsfw || 0);
      els.popularPath.value = s.popularPath || "";
      els.latestPath.value = s.latestPath || "";
      els.searchPath.value = s.searchPath || "";
      els.itemSelector.value = s.itemSelector || "";
      els.listSelector.value = (s.type === "anime" ? s.episodeSelector : s.chapterSelector) || "";
      els.mediaSelector.value = (s.type === "anime" ? s.videoSelector : s.pageSelector) || "";
      updateIssueLink();
      window.scrollTo({ top: 0, behavior: "smooth" });
      showStatus(`Loaded "${s.name}" into the form above for editing.`, "");
      return;
    }

    const delBtn = e.target.closest("[data-delete]");
    if (delBtn) {
      const idx = Number(delBtn.dataset.delete);
      const removed = state.sites.splice(idx, 1)[0];
      renderSites();
      if (removed) {
        await pushSitesToGitHub(`Remove ${removed.type} site: ${removed.name}`);
      }
    }
  });

  els.refreshSitesBtn.addEventListener("click", loadSites);

  // Initialize
  detectRepoFromLocation();
  populatePresets();
  loadSites();
})();
