#!/usr/bin/env python3
"""
Packages compiled signed APKs, icons, repo.json (with SHA-256 signingKeyFingerprint),
index.min.json, and the Web Dashboard into _site/ ready for GitHub Pages deployment.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITES_JSON = ROOT / "sites.json"
GENERATED_DIR = ROOT / "generated"
WEB_DIR = ROOT / "web"
OUT_DIR = ROOT / "_site"


def compute_signing_fingerprint() -> str:
    keystore_rel = os.environ.get("KEYSTORE_PATH", "keystore/repo-signing.jks")
    keystore_path = ROOT / keystore_rel
    store_pass = os.environ.get("KEYSTORE_PASSWORD", "aniyomirepo123")
    key_alias = os.environ.get("KEY_ALIAS", "aniyomi")

    if not keystore_path.exists():
        raise FileNotFoundError(f"Signing keystore not found at {keystore_path}")

    with tempfile.NamedTemporaryFile(suffix=".der", delete=False) as tmp:
        der_path = Path(tmp.name)

    try:
        subprocess.run(
            [
                "keytool",
                "-exportcert",
                "-keystore",
                str(keystore_path),
                "-storepass",
                store_pass,
                "-alias",
                key_alias,
                "-file",
                str(der_path),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        cert_bytes = der_path.read_bytes()
        return hashlib.sha256(cert_bytes).hexdigest().lower()
    finally:
        der_path.unlink(missing_ok=True)


def main() -> None:
    config = json.loads(SITES_JSON.read_text(encoding="utf-8"))
    repo_meta = config.get("repoMeta", {})

    gh_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if "/" in gh_repo:
        owner, repo_name = gh_repo.split("/", 1)
    else:
        owner = repo_meta.get("owner", "BCAMLOARD")
        repo_name = repo_meta.get("repo", "aniyomi-repo")

    website_url = f"https://{owner.lower()}.github.io/{repo_name}"
    fingerprint = compute_signing_fingerprint()
    print(f"Signing certificate SHA-256 fingerprint: {fingerprint}")

    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Copy Web Dashboard files to root of GitHub Pages
    if WEB_DIR.exists():
        for item in WEB_DIR.iterdir():
            dest = OUT_DIR / item.name
            if item.is_dir():
                shutil.copytree(item, dest)
            else:
                shutil.copy2(item, dest)

    shutil.copy2(SITES_JSON, OUT_DIR / "sites.json")
    (OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    catalogs = {"anime": [], "manga": []}

    for site_type in ("anime", "manga"):
        (OUT_DIR / site_type / "apk").mkdir(parents=True, exist_ok=True)
        (OUT_DIR / site_type / "icon").mkdir(parents=True, exist_ok=True)

    if GENERATED_DIR.exists():
        for mod_dir in sorted(GENERATED_DIR.iterdir()):
            meta_file = mod_dir / "metadata.json"
            if not meta_file.exists():
                continue

            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            site_type = meta["type"]
            pkg_name = meta["pkg"]
            target_apk_name = meta["apk"]

            release_dir = mod_dir / "build" / "outputs" / "apk" / "release"
            apks = sorted(p for p in release_dir.glob("*.apk") if not p.name.endswith("-unsigned.apk"))
            if not apks:
                raise RuntimeError(f"No signed release APK found in {release_dir}")

            shutil.copy2(apks[0], OUT_DIR / site_type / "apk" / target_apk_name)

            icon_src = mod_dir / "src" / "main" / "res" / "mipmap-xxxhdpi" / "ic_launcher.png"
            if icon_src.exists():
                shutil.copy2(icon_src, OUT_DIR / site_type / "icon" / f"{pkg_name}.png")

            entry = {
                "name": meta["name"],
                "pkg": pkg_name,
                "apk": target_apk_name,
                "lang": meta["lang"],
                "code": meta["code"],
                "version": meta["version"],
                "nsfw": meta["nsfw"],
                "sources": meta["sources"],
            }
            catalogs[site_type].append(entry)
            print(f"Packaged [{site_type.upper()}] {target_apk_name}")

    anime_repo_json = {
        "meta": {
            "name": repo_meta.get("animeRepoName", f"{owner} Custom Anime Repo"),
            "shortName": repo_meta.get("shortName", owner),
            "website": website_url,
            "signingKeyFingerprint": fingerprint,
        }
    }
    manga_repo_json = {
        "meta": {
            "name": repo_meta.get("mangaRepoName", f"{owner} Custom Manga & Manhwa Repo"),
            "shortName": repo_meta.get("shortName", owner),
            "website": website_url,
            "signingKeyFingerprint": fingerprint,
        }
    }

    (OUT_DIR / "anime" / "repo.json").write_text(
        json.dumps(anime_repo_json, indent=2), encoding="utf-8"
    )
    (OUT_DIR / "manga" / "repo.json").write_text(
        json.dumps(manga_repo_json, indent=2), encoding="utf-8"
    )

    for site_type in ("anime", "manga"):
        entries = catalogs[site_type]
        (OUT_DIR / site_type / "index.min.json").write_text(
            json.dumps(entries, separators=(",", ":")), encoding="utf-8"
        )
        (OUT_DIR / site_type / "index.json").write_text(
            json.dumps(entries, indent=2), encoding="utf-8"
        )

    build_info = {
        "owner": owner,
        "repo": repo_name,
        "website": website_url,
        "animeRepoUrl": f"{website_url}/anime/index.min.json",
        "mangaRepoUrl": f"{website_url}/manga/index.min.json",
        "signingKeyFingerprint": fingerprint,
        "counts": {
            "anime": len(catalogs["anime"]),
            "manga": len(catalogs["manga"]),
        },
    }
    (OUT_DIR / "build-info.json").write_text(json.dumps(build_info, indent=2), encoding="utf-8")
    print("Successfully built Aniyomi repo output in _site/")


if __name__ == "__main__":
    main()
