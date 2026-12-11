# BCAMLOARD Custom Aniyomi Extension Repository

A self-hosted **Aniyomi Anime & Manhwa/Manga Extension Repository Builder** with a built-in **Web Dashboard** where you can paste website links, pick a layout preset (or custom CSS selectors), and automatically compile signed `.apk` extensions + `index.min.json` & `repo.json` catalogs via GitHub Actions (**0 MB disk/RAM used on your phone or VM**).

---

## 1. Your Aniyomi Repository URLs

Once pushed to `https://github.com/BCAMLOARD/aniyomi-repo` (with GitHub Pages enabled on the `gh-pages` branch):

- **Web Dashboard (Add/Edit Website Links):**
  `https://bcamloard.github.io/aniyomi-repo/`
- **Anime Extension Repo URL:**
  `https://bcamloard.github.io/aniyomi-repo/anime/index.min.json`
- **Manga / Manhwa Extension Repo URL:**
  `https://bcamloard.github.io/aniyomi-repo/manga/index.min.json`

> **Instant Raw GitHub Fallback URLs** (work immediately right after the first GitHub Action finishes, even before GitHub Pages DNS propagates):
> - Anime: `https://raw.githubusercontent.com/BCAMLOARD/aniyomi-repo/gh-pages/anime/index.min.json`
> - Manga/Manhwa: `https://raw.githubusercontent.com/BCAMLOARD/aniyomi-repo/gh-pages/manga/index.min.json`

### Adding to Aniyomi (One-Time Setup)
1. Open **Aniyomi** on Android.
2. Go to **More → Settings → Browse → Anime extension repos → + Add** and paste the **Anime Repo URL**.
3. Go to **More → Settings → Browse → Manga extension repos → + Add** and paste the **Manga / Manhwa Repo URL**.
4. Return to **Browse → Extensions**, pull down to refresh, and tap **Install** on your extensions!

---

## 2. Three Ways to Add New Website Links

### Method A: Web Dashboard (`https://bcamloard.github.io/aniyomi-repo/`)
1. Open your Web Dashboard in any phone or desktop browser.
2. Paste the **Website Link**, pick **Anime** or **Manhwa / Manga**, and choose an **Engine Preset**:
   - **Manga / Manhwa:** `Auto-Detect`, `WordPress Madara`, `MangaThemesia / MangaStream`, `RSS / OPDS`, or `Custom CSS Selectors`.
   - **Anime:** `Auto-Detect`, `WordPress / AnimeStream`, `RSS / Atom Video`, `Open HTTP Directory`, or `Custom CSS Selectors`.
3. Click **Add Website & Build Repo** (using a local GitHub Token) **or** click **Submit via GitHub Issue (No Token)** to trigger GitHub Actions in 1 tap.

### Method B: GitHub Actions Tab ("Run workflow")
1. Open your repo on GitHub → **Actions → Build & Publish Aniyomi Repo → Run workflow**.
2. Paste the **Website URL**, choose **anime** or **manga**, and click **Run workflow**.

### Method C: Live Inside Aniyomi Extension Settings (No Rebuild Needed!)
Every generated extension implements `ConfigurableAnimeSource` / `ConfigurableSource`. Inside Aniyomi:
- Go to **Browse → Anime / Manga Sources → ⚙️ Settings** next to any installed extension from this repo.
- You can change the **Website Base URL** (great if a site changes domain!), **Engine Preset**, **URL paths**, or **CSS Selectors** live on your phone without rebuilding the APK.

---

## 3. Initial Push to `BCAMLOARD` on GitHub

1. Create a new **Public** repository named **`aniyomi-repo`** under [`https://github.com/orgs/BCAMLOARD/repositories`](https://github.com/orgs/BCAMLOARD/repositories) (leave *"Add a README"* unchecked).
   *(Note: Public repositories get free GitHub Pages & unlimited GitHub Actions build minutes.)*
2. Push this folder from Termux:
   ```bash
   cd ~/projects/aniyomi-repo
   gh auth login
   git remote add origin https://github.com/BCAMLOARD/aniyomi-repo.git
   git push -u origin main
   ```
3. Wait ~2 minutes for **Actions → Build & Publish Aniyomi Repo** to turn green ✅.
4. On GitHub, verify **Settings → Pages** is set to **Deploy from a branch → `gh-pages` / `(root)`**.
