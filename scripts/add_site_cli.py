#!/usr/bin/env python3
"""
CLI / GitHub Actions helper to add or update a website entry in sites.json.
Used by workflow_dispatch, GitHub Issue form automation, and local CLI usage.
"""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SITES_JSON = ROOT / "sites.json"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]", "", text.lower())
    if not slug:
        slug = "site"
    if slug[0].isdigit():
        slug = "s" + slug
    return slug[:32]


def derive_name_from_url(url: str) -> str:
    host = (urlparse(url).hostname or "Custom Site").lower()
    for prefix in ("www.", "m.", "ww1.", "ww2."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    core = host.split(".")[0]
    return core.replace("-", " ").replace("_", " ").title() or "Custom Site"


def main() -> None:
    parser = argparse.ArgumentParser(description="Add or update a website in sites.json")
    parser.add_argument("--url", required=True, help="Base website URL (https://...)")
    parser.add_argument("--type", choices=["anime", "manga"], required=True, help="Extension type")
    parser.add_argument("--name", default="", help="Display name in Aniyomi")
    parser.add_argument("--lang", default="en", help="ISO language code (e.g. en, all)")
    parser.add_argument("--preset", default="auto", help="Site engine preset")
    parser.add_argument("--nsfw", type=int, default=0, help="0 = Safe, 1 = NSFW")
    parser.add_argument("--popular-path", default="", help="Popular page path")
    parser.add_argument("--latest-path", default="", help="Latest updates page path")
    parser.add_argument("--search-path", default="", help="Search URL path")
    parser.add_argument("--item-selector", default="", help="CSS selector for catalog cards")
    parser.add_argument("--episode-or-chapter-selector", default="", help="CSS selector for episodes/chapters")
    parser.add_argument("--media-selector", default="", help="CSS selector for video or reader images")
    args = parser.parse_args()

    raw_url = args.url.strip().rstrip("/")
    if not raw_url.startswith(("http://", "https://")):
        raw_url = "https://" + raw_url
    parsed = urlparse(raw_url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"

    name = args.name.strip() or derive_name_from_url(base_url)
    site_id = slugify(name)

    data = json.loads(SITES_JSON.read_text(encoding="utf-8"))
    sites = data.setdefault("sites", [])

    existing = next((s for s in sites if s.get("type") == args.type and s.get("id") == site_id), None)
    if existing:
        existing["baseUrl"] = base_url
        existing["name"] = name
        existing["lang"] = args.lang.strip() or "en"
        existing["preset"] = args.preset.strip() or "auto"
        existing["nsfw"] = 1 if args.nsfw else 0
        existing["versionCode"] = int(existing.get("versionCode", 1)) + 1
        if args.popular_path.strip():
            existing["popularPath"] = args.popular_path.strip()
        if args.latest_path.strip():
            existing["latestPath"] = args.latest_path.strip()
        if args.search_path.strip():
            existing["searchPath"] = args.search_path.strip()
        if args.item_selector.strip():
            existing["itemSelector"] = args.item_selector.strip()
        if args.type == "anime":
            if args.episode_or_chapter_selector.strip():
                existing["episodeSelector"] = args.episode_or_chapter_selector.strip()
            if args.media_selector.strip():
                existing["videoSelector"] = args.media_selector.strip()
        else:
            if args.episode_or_chapter_selector.strip():
                existing["chapterSelector"] = args.episode_or_chapter_selector.strip()
            if args.media_selector.strip():
                existing["pageSelector"] = args.media_selector.strip()
        print(f"Updated [{args.type}] {name} ({base_url}) -> v{existing['versionCode']}")
    else:
        entry = {
            "id": site_id,
            "name": name,
            "type": args.type,
            "baseUrl": base_url,
            "lang": args.lang.strip() or "en",
            "versionCode": 1,
            "nsfw": 1 if args.nsfw else 0,
            "preset": args.preset.strip() or "auto",
            "popularPath": args.popular_path.strip(),
            "latestPath": args.latest_path.strip(),
            "searchPath": args.search_path.strip(),
            "itemSelector": args.item_selector.strip(),
            "titleSelector": "",
            "thumbSelector": "",
            "nextPageSelector": "",
        }
        if args.type == "anime":
            entry["episodeSelector"] = args.episode_or_chapter_selector.strip()
            entry["videoSelector"] = args.media_selector.strip()
        else:
            entry["chapterSelector"] = args.episode_or_chapter_selector.strip()
            entry["pageSelector"] = args.media_selector.strip()
        sites.append(entry)
        print(f"Added [{args.type}] {name} ({base_url})")

    SITES_JSON.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
