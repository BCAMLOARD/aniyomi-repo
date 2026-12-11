#!/usr/bin/env python3
"""
Generates Android Gradle subprojects under generated/ for every website entry in sites.json.
Zero third-party Python dependencies required (uses Python 3 stdlib only).
"""

import hashlib
import json
import os
import re
import shutil
import struct
import zlib
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent.parent
SITES_JSON = ROOT / "sites.json"
TEMPLATES_DIR = ROOT / "templates"
GENERATED_DIR = ROOT / "generated"

PRESET_DEFAULTS = {
    "anime": {
        "auto": {
            "popularPath": "/page/{page}/",
            "latestPath": "/page/{page}/",
            "searchPath": "/?s={query}",
        },
        "wordpress_video": {
            "popularPath": "/anime/?page={page}&order=popular",
            "latestPath": "/anime/?page={page}&order=update",
            "searchPath": "/page/{page}/?s={query}",
        },
        "rss_video": {
            "popularPath": "/feed/",
            "latestPath": "/feed/",
            "searchPath": "/?s={query}&feed=rss2",
        },
        "directory": {
            "popularPath": "/",
            "latestPath": "/",
            "searchPath": "/",
        },
        "custom": {
            "popularPath": "/",
            "latestPath": "/",
            "searchPath": "/?s={query}",
        },
    },
    "manga": {
        "auto": {
            "popularPath": "/manga/page/{page}/?m_orderby=views",
            "latestPath": "/manga/page/{page}/?m_orderby=latest",
            "searchPath": "/page/{page}/?s={query}&post_type=wp-manga",
        },
        "madara": {
            "popularPath": "/manga/page/{page}/?m_orderby=views",
            "latestPath": "/manga/page/{page}/?m_orderby=latest",
            "searchPath": "/page/{page}/?s={query}&post_type=wp-manga",
        },
        "mangathemesia": {
            "popularPath": "/manga/?page={page}&order=popular",
            "latestPath": "/manga/?page={page}&order=update",
            "searchPath": "/page/{page}/?s={query}",
        },
        "rss_images": {
            "popularPath": "/feed/",
            "latestPath": "/feed/",
            "searchPath": "/?s={query}&feed=rss2",
        },
        "custom": {
            "popularPath": "/",
            "latestPath": "/",
            "searchPath": "/?s={query}",
        },
    },
}


def sanitize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]", "", raw.lower())
    if not slug:
        slug = "site"
    if slug[0].isdigit():
        slug = "s" + slug
    return slug[:32]


def kotlin_escape(val: str) -> str:
    return (
        val.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("\n", "\\n")
        .replace("\r", "")
    )


def generate_source_id(name: str, lang: str, version_id: int = 1) -> int:
    key = f"{name.lower()}/{lang}/{version_id}".encode("utf-8")
    digest = hashlib.md5(key).digest()
    return int.from_bytes(digest[:8], "big") & 0x7FFFFFFFFFFFFFFF


# Minimal 5x7 bitmap font for rendering initials onto generated PNG icons
FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
}


def make_icon_png(label: str, site_type: str, out_path: Path, size: int = 192) -> None:
    digest = hashlib.sha256(f"{site_type}:{label}".encode("utf-8")).digest()
    if site_type == "anime":
        bg = (45 + (digest[0] % 80), 80 + (digest[1] % 90), 190 + (digest[2] % 55))
    else:
        bg = (140 + (digest[0] % 85), 55 + (digest[1] % 75), 130 + (digest[2] % 95))

    words = [w for w in re.split(r"[^A-Za-z0-9]+", label.upper()) if w]
    if len(words) >= 2:
        initials = (words[0][0] + words[1][0])[:2]
    elif words:
        initials = words[0][:2]
    else:
        initials = "AN" if site_type == "anime" else "MG"

    glyphs = [FONT_5X7.get(ch, FONT_5X7["A"]) for ch in initials]
    scale = 11
    glyph_w = 5 * scale
    glyph_h = 7 * scale
    gap = 2 * scale
    total_w = len(glyphs) * glyph_w + (len(glyphs) - 1) * gap
    start_x = (size - total_w) // 2
    start_y = (size - glyph_h) // 2
    radius = size // 5

    rows = []
    for y in range(size):
        row = bytearray([0])  # PNG filter type 0
        for x in range(size):
            # Rounded square mask
            in_corner = False
            cx, cy = 0, 0
            if x < radius and y < radius:
                cx, cy, in_corner = radius, radius, True
            elif x >= size - radius and y < radius:
                cx, cy, in_corner = size - radius - 1, radius, True
            elif x < radius and y >= size - radius:
                cx, cy, in_corner = radius, size - radius - 1, True
            elif x >= size - radius and y >= size - radius:
                cx, cy, in_corner = size - radius - 1, size - radius - 1, True

            if in_corner and ((x - cx) ** 2 + (y - cy) ** 2 > radius ** 2):
                row.extend((0, 0, 0, 0))
                continue

            # Check letter pixels
            is_fg = False
            if start_y <= y < start_y + glyph_h and start_x <= x < start_x + total_w:
                rel_x = x - start_x
                rel_y = (y - start_y) // scale
                stride = glyph_w + gap
                g_idx = rel_x // stride
                in_g_x = rel_x % stride
                if g_idx < len(glyphs) and in_g_x < glyph_w:
                    col = in_g_x // scale
                    if glyphs[g_idx][rel_y][col] == "1":
                        is_fg = True

            if is_fg:
                row.extend((255, 255, 255, 255))
            else:
                # Subtle vertical gradient
                shade = int((1.0 - 0.22 * (y / size)) * 255)
                r = min(255, (bg[0] * shade) // 255)
                g = min(255, (bg[1] * shade) // 255)
                b = min(255, (bg[2] * shade) // 255)
                row.extend((r, g, b, 255))
        rows.append(bytes(row))

    raw_data = b"".join(rows)

    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw_data, 9)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", idat)
        + png_chunk(b"IEND", b"")
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png_bytes)


def main() -> None:
    if not SITES_JSON.exists():
        raise SystemExit(f"Missing {SITES_JSON}")

    config = json.loads(SITES_JSON.read_text(encoding="utf-8"))
    sites = config.get("sites", [])

    if GENERATED_DIR.exists():
        shutil.rmtree(GENERATED_DIR)
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    anime_tmpl = (TEMPLATES_DIR / "CustomAnimeSource.kt.tmpl").read_text(encoding="utf-8")
    manga_tmpl = (TEMPLATES_DIR / "CustomMangaSource.kt.tmpl").read_text(encoding="utf-8")

    used_slugs = set()

    for idx, site in enumerate(sites, start=1):
        site_type = site.get("type", "anime").strip().lower()
        if site_type not in ("anime", "manga"):
            raise ValueError(f"Invalid site type '{site_type}' at index {idx}")

        base_url = site.get("baseUrl", "").strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise ValueError(f"Site baseUrl must start with http:// or https:// (got '{base_url}')")

        parsed_host = urlparse(base_url).hostname or f"site{idx}"
        site_name = site.get("name", "").strip() or parsed_host
        raw_id = site.get("id", "").strip() or site_name
        slug = sanitize_slug(raw_id)
        while f"{site_type}:{slug}" in used_slugs:
            slug = f"{slug}{idx}"
        used_slugs.add(f"{site_type}:{slug}")

        lang = site.get("lang", "en").strip().lower() or "en"
        lang_pkg = "all" if lang == "all" else re.sub(r"[^a-z]", "", lang) or "en"
        version_code = int(site.get("versionCode", 1))
        nsfw = 1 if int(site.get("nsfw", 0)) > 0 else 0
        preset = site.get("preset", "auto").strip() or "auto"

        defaults = PRESET_DEFAULTS[site_type].get(preset, PRESET_DEFAULTS[site_type]["auto"])
        popular_path = site.get("popularPath", "").strip() or defaults["popularPath"]
        latest_path = site.get("latestPath", "").strip() or defaults["latestPath"]
        search_path = site.get("searchPath", "").strip() or defaults["searchPath"]

        module_name = f"{site_type}-{slug}"
        mod_dir = GENERATED_DIR / module_name
        mod_dir.mkdir(parents=True, exist_ok=True)

        if site_type == "anime":
            pkg_name = f"eu.kanade.tachiyomi.animeextension.{lang_pkg}.{slug}"
            version_name = f"14.{version_code}"
            apk_base = f"aniyomi-{lang_pkg}.{slug}-v{version_name}"
            app_label = f"Aniyomi: {site_name}"
            class_name = "CustomAnimeExt"
            stub_proj = ":stubs-anime"
            manifest_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature android:name="tachiyomi.animeextension" />
    <application
        android:icon="@mipmap/ic_launcher"
        android:allowBackup="false"
        android:label="{xml_escape(app_label)}"
        android:usesCleartextTraffic="true">
        <meta-data android:name="tachiyomi.animeextension.class" android:value=".{class_name}" />
        <meta-data android:name="tachiyomi.animeextension.nsfw" android:value="{nsfw}" />
        <meta-data android:name="aniyomix.name" android:value="{xml_escape(site_name)}" />
        <meta-data android:name="aniyomix.extensionLib" android:value="14" />
        <meta-data android:name="aniyomix.contentWarning" android:value="{2 if nsfw else 0}" />
        <meta-data android:name="aniyomix.torrent" android:value="false" />
    </application>
</manifest>
"""
            kt_code = (
                anime_tmpl.replace("__PACKAGE_NAME__", pkg_name)
                .replace("__CLASS_NAME__", class_name)
                .replace("__SITE_NAME__", kotlin_escape(site_name))
                .replace("__DEFAULT_BASE_URL__", kotlin_escape(base_url))
                .replace("__LANG__", kotlin_escape(lang))
                .replace("__PRESET__", kotlin_escape(preset))
                .replace("__POPULAR_PATH__", kotlin_escape(popular_path))
                .replace("__LATEST_PATH__", kotlin_escape(latest_path))
                .replace("__SEARCH_PATH__", kotlin_escape(search_path))
                .replace("__ITEM_SELECTOR__", kotlin_escape(site.get("itemSelector", "")))
                .replace("__TITLE_SELECTOR__", kotlin_escape(site.get("titleSelector", "")))
                .replace("__THUMB_SELECTOR__", kotlin_escape(site.get("thumbSelector", "")))
                .replace("__EPISODE_SELECTOR__", kotlin_escape(site.get("episodeSelector", "")))
                .replace("__VIDEO_SELECTOR__", kotlin_escape(site.get("videoSelector", "")))
                .replace("__NEXT_PAGE_SELECTOR__", kotlin_escape(site.get("nextPageSelector", "")))
            )
        else:
            pkg_name = f"eu.kanade.tachiyomi.extension.{lang_pkg}.{slug}"
            version_name = f"1.4.{version_code}"
            apk_base = f"tachiyomi-{lang_pkg}.{slug}-v{version_name}"
            app_label = f"Tachiyomi: {site_name}"
            class_name = "CustomMangaExt"
            stub_proj = ":stubs-manga"
            manifest_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature android:name="tachiyomi.extension" />
    <application
        android:icon="@mipmap/ic_launcher"
        android:allowBackup="false"
        android:label="{xml_escape(app_label)}"
        android:usesCleartextTraffic="true">
        <meta-data android:name="tachiyomi.extension.class" android:value=".{class_name}" />
        <meta-data android:name="tachiyomi.extension.nsfw" android:value="{nsfw}" />
    </application>
</manifest>
"""
            kt_code = (
                manga_tmpl.replace("__PACKAGE_NAME__", pkg_name)
                .replace("__CLASS_NAME__", class_name)
                .replace("__SITE_NAME__", kotlin_escape(site_name))
                .replace("__DEFAULT_BASE_URL__", kotlin_escape(base_url))
                .replace("__LANG__", kotlin_escape(lang))
                .replace("__PRESET__", kotlin_escape(preset))
                .replace("__POPULAR_PATH__", kotlin_escape(popular_path))
                .replace("__LATEST_PATH__", kotlin_escape(latest_path))
                .replace("__SEARCH_PATH__", kotlin_escape(search_path))
                .replace("__ITEM_SELECTOR__", kotlin_escape(site.get("itemSelector", "")))
                .replace("__TITLE_SELECTOR__", kotlin_escape(site.get("titleSelector", "")))
                .replace("__THUMB_SELECTOR__", kotlin_escape(site.get("thumbSelector", "")))
                .replace("__CHAPTER_SELECTOR__", kotlin_escape(site.get("chapterSelector", "")))
                .replace("__PAGE_SELECTOR__", kotlin_escape(site.get("pageSelector", "")))
                .replace("__NEXT_PAGE_SELECTOR__", kotlin_escape(site.get("nextPageSelector", "")))
            )

        build_gradle = f"""plugins {{
    id 'com.android.application'
    id 'kotlin-android'
}}

android {{
    namespace '{pkg_name}'
    compileSdk rootProject.ext.compile_sdk

    defaultConfig {{
        applicationId '{pkg_name}'
        minSdk rootProject.ext.min_sdk
        targetSdk rootProject.ext.target_sdk
        versionCode {version_code}
        versionName '{version_name}'
        base {{
            archivesName = "{apk_base}"
        }}
    }}

    signingConfigs {{
        release {{
            storeFile rootProject.file(System.getenv("KEYSTORE_PATH") ?: "keystore/repo-signing.jks")
            storePassword(System.getenv("KEYSTORE_PASSWORD") ?: "aniyomirepo123")
            keyAlias(System.getenv("KEY_ALIAS") ?: "aniyomi")
            keyPassword(System.getenv("KEY_PASSWORD") ?: "aniyomirepo123")
        }}
    }}

    buildTypes {{
        release {{
            signingConfig signingConfigs.release
            minifyEnabled false
            shrinkResources false
        }}
    }}

    dependenciesInfo {{
        includeInApk = false
        includeInBundle = false
    }}

    buildFeatures {{
        buildConfig = false
        aidl = false
        renderScript = false
        resValues = false
        shaders = false
    }}

    compileOptions {{
        sourceCompatibility JavaVersion.VERSION_1_8
        targetCompatibility JavaVersion.VERSION_1_8
    }}

    kotlinOptions {{
        jvmTarget = '1.8'
    }}
}}

dependencies {{
    compileOnly project('{stub_proj}')
}}
"""
        (mod_dir / "build.gradle").write_text(build_gradle, encoding="utf-8")

        manifest_path = mod_dir / "src" / "main" / "AndroidManifest.xml"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(manifest_xml, encoding="utf-8")

        kt_dir = mod_dir / "src" / "main" / "java" / Path(*pkg_name.split("."))
        kt_dir.mkdir(parents=True, exist_ok=True)
        (kt_dir / f"{class_name}.kt").write_text(kt_code, encoding="utf-8")

        icon_path = mod_dir / "src" / "main" / "res" / "mipmap-xxxhdpi" / "ic_launcher.png"
        make_icon_png(site_name, site_type, icon_path)

        source_id = generate_source_id(site_name, lang, 1)
        metadata = {
            "type": site_type,
            "name": app_label,
            "pkg": pkg_name,
            "apk": f"{apk_base}.apk",
            "lang": lang,
            "code": version_code,
            "version": version_name,
            "nsfw": nsfw,
            "sources": [
                {
                    "id": source_id,
                    "lang": lang,
                    "name": site_name,
                    "baseUrl": base_url,
                }
            ],
        }
        (mod_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        print(f"Generated [{site_type.upper()}] {site_name} -> {pkg_name} ({apk_base}.apk)")


if __name__ == "__main__":
    main()
