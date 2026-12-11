# Public Zero-Login Relay Setup (Option 2)

Deploy **either** the free **Cloudflare Worker** (recommended — instant HTTPS, 100k req/day free) **or** the **Oracle Cloud VM Python relay**, then set its HTTPS URL as `PUBLIC_RELAY_URL` in `web/app.js`.

---

## Step 1: Create a Fine-Grained GitHub Token (1 Minute)
1. Go to https://github.com/settings/personal-access-tokens/new
2. **Resource owner:** `BCAMLOARD`
3. **Repository access:** Only select repositories → **`BCAMLOARD/aniyomi-repo`**
4. **Repository permissions:**
   - **Contents:** `Read and write`
   - **Actions:** `Read-only`
5. Click **Generate token** and copy it (`github_pat_...`).

---

## Step 2A: Deploy on Cloudflare Workers (Recommended — 2 Minutes, Free HTTPS)
1. Sign up/log in at https://dash.cloudflare.com → **Workers & Pages → Create Worker** (or use Wrangler CLI: `cd relay && npx wrangler deploy`).
2. Paste `relay/cloudflare-worker.js` into the Worker editor and click **Deploy**.
3. Go to **Worker Settings → Variables and Secrets → Add**:
   - **Type:** Secret
   - **Name:** `GITHUB_TOKEN`
   - **Value:** *(paste your `github_pat_...` token)*
4. Copy your Worker HTTPS URL (e.g. `https://aniyomi-repo-relay.<your-subdomain>.workers.dev`).

## Step 2B: Or Run on Your Oracle Cloud VM (Zero Dependencies)
```bash
export GITHUB_TOKEN="github_pat_..."
export GH_OWNER="BCAMLOARD"
export GH_REPO="aniyomi-repo"
export PORT="8787"
python3 relay/oracle-vm-relay.py
```
Expose port `8787` over **HTTPS** using Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:8787`) or Caddy/Nginx.

---

## Step 3: Connect the Relay URL to Your Web Dashboard
Open `web/app.js`, set:
```js
const DEFAULT_PUBLIC_RELAY_URL = "https://aniyomi-repo-relay.<your-subdomain>.workers.dev";
```
Push to `main` — now **any visitor** on `https://bcamloard.github.io/aniyomi-repo/` can paste a website link and generate signed Aniyomi extensions for everyone with **zero login**!
