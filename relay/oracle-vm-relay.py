#!/usr/bin/env python3
"""
Self-hosted Zero-Dependency Python 3 Public Relay for Oracle Cloud VM.
Provides the exact same /api/add-site and /api/status endpoints as cloudflare-worker.js.

Run on Oracle Cloud VM (behind HTTPS reverse proxy like Caddy, Nginx, or Cloudflare Tunnel):
  export GITHUB_TOKEN="github_pat_..."
  export GH_OWNER="BCAMLOARD"
  export GH_REPO="aniyomi-repo"
  export PORT="8787"
  python3 oracle-vm-relay.py
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

GH_OWNER = os.environ.get("GH_OWNER", "BCAMLOARD")
GH_REPO = os.environ.get("GH_REPO", "aniyomi-repo")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "https://bcamloard.github.io")
PORT = int(os.environ.get("PORT", "8787"))

ALLOWED_PRESETS = {
    "auto",
    "madara",
    "mangathemesia",
    "wordpress_video",
    "rss_video",
    "rss_images",
    "directory",
    "custom",
}

IP_HITS = defaultdict(list)
MAX_HITS_PER_HOUR = 5
WINDOW_SEC = 3600


def check_rate_limit(ip: str) -> bool:
    now = time.time()
    hits = [t for t in IP_HITS[ip] if now - t < WINDOW_SEC]
    if len(hits) >= MAX_HITS_PER_HOUR:
        IP_HITS[ip] = hits
        return False
    hits.append(now)
    IP_HITS[ip] = hits
    return True


def is_private_host(host: str) -> bool:
    h = (host or "").lower()
    if not h or "." not in h or h == "localhost" or h.endswith(".local"):
        return True
    if h.startswith(("127.", "10.", "192.168.", "169.254.")):
        return True
    return bool(re.match(r"^172\.(1[6-9]|2\d|3[01])\.", h))


class RelayHandler(BaseHTTPRequestHandler):
    def _send_cors_headers(self):
        origin = self.headers.get("Origin", "")
        allow = (
            origin
            if origin == ALLOWED_ORIGIN
            or origin.startswith(("http://localhost:", "http://127.0.0.1:"))
            else ALLOWED_ORIGIN
        )
        self.send_header("Access-Control-Allow-Origin", allow)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Vary", "Origin")

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == "/api/health":
            return self._send_json(200, {"ok": True, "repo": f"{GH_OWNER}/{GH_REPO}"})

        if self.path == "/api/status":
            if not GITHUB_TOKEN:
                return self._send_json(500, {"ok": False, "error": "GITHUB_TOKEN not set"})
            req = urllib.request.Request(
                f"https://api.github.com/repos/{GH_OWNER}/{GH_REPO}/actions/runs?per_page=1",
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {GITHUB_TOKEN}",
                    "User-Agent": "aniyomi-public-relay",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                runs = data.get("workflow_runs") or []
                run = runs[0] if runs else None
                return self._send_json(
                    200,
                    {
                        "ok": True,
                        "run": {
                            "id": run["id"],
                            "status": run["status"],
                            "conclusion": run["conclusion"],
                            "updated_at": run["updated_at"],
                            "html_url": run["html_url"],
                        }
                        if run
                        else None,
                    },
                )
            except Exception as e:
                return self._send_json(502, {"ok": False, "error": str(e)})

        return self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self):
        if self.path != "/api/add-site":
            return self._send_json(404, {"ok": False, "error": "Not found"})

        if not GITHUB_TOKEN:
            return self._send_json(500, {"ok": False, "error": "GITHUB_TOKEN not set"})

        client_ip = self.headers.get("CF-Connecting-IP") or self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]
        if not check_rate_limit(client_ip):
            return self._send_json(429, {"ok": False, "error": "Rate limit reached (max 5 submissions/hour)."})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(min(length, 16384)).decode("utf-8"))
        except Exception:
            return self._send_json(400, {"ok": False, "error": "Invalid JSON body"})

        site_url = str(body.get("site_url") or body.get("baseUrl") or "").strip().rstrip("/")
        if not site_url:
            return self._send_json(400, {"ok": False, "error": "Missing website URL"})
        if not site_url.startswith(("http://", "https://")):
            site_url = "https://" + site_url

        parsed = urlparse(site_url)
        if parsed.scheme not in ("http", "https") or is_private_host(parsed.hostname or ""):
            return self._send_json(400, {"ok": False, "error": "Only public http/https website URLs are allowed"})

        site_type = str(body.get("site_type") or body.get("type") or "anime").strip().lower()
        if site_type not in ("anime", "manga"):
            return self._send_json(400, {"ok": False, "error": "site_type must be 'anime' or 'manga'"})

        preset = str(body.get("preset") or "auto").strip().lower()
        safe_preset = preset if preset in ALLOWED_PRESETS else "auto"
        safe_lang = re.sub(r"[^a-z]", "", str(body.get("lang") or "en").lower())[:5] or "en"

        payload = {
            "site_url": f"{parsed.scheme}://{parsed.netloc}",
            "site_type": site_type,
            "site_name": str(body.get("site_name") or body.get("name") or "").strip()[:60],
            "preset": safe_preset,
            "lang": safe_lang,
            "nsfw": 1 if int(body.get("nsfw") or 0) else 0,
            "popularPath": str(body.get("popularPath") or "").strip()[:200],
            "latestPath": str(body.get("latestPath") or "").strip()[:200],
            "searchPath": str(body.get("searchPath") or "").strip()[:200],
            "itemSelector": str(body.get("itemSelector") or "").strip()[:200],
            "listSelector": str(body.get("listSelector") or "").strip()[:200],
            "mediaSelector": str(body.get("mediaSelector") or "").strip()[:200],
        }

        req_data = json.dumps({"event_type": "add-site", "client_payload": payload}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.github.com/repos/{GH_OWNER}/{GH_REPO}/dispatches",
            data=req_data,
            method="POST",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "User-Agent": "aniyomi-public-relay",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15):
                pass
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            return self._send_json(502, {"ok": False, "error": f"GitHub API {e.code}: {err_msg}"})
        except Exception as e:
            return self._send_json(502, {"ok": False, "error": str(e)})

        pages_base = f"https://{GH_OWNER.lower()}.github.io/{GH_REPO}"
        return self._send_json(
            202,
            {
                "ok": True,
                "message": "Website queued! GitHub Actions is compiling the signed Aniyomi .apk and updating index.min.json (~1-2 min).",
                "site": payload,
                "repoUrls": {
                    "anime": f"{pages_base}/anime/index.min.json",
                    "manga": f"{pages_base}/manga/index.min.json",
                },
            },
        )


if __name__ == "__main__":
    print(f"Starting Aniyomi Public Relay on 0.0.0.0:{PORT} for {GH_OWNER}/{GH_REPO}")
    ThreadingHTTPServer(("0.0.0.0", PORT), RelayHandler).serve_forever()
