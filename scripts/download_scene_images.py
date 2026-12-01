#!/usr/bin/env python3
"""
Download unique topic-relevant images for every scene, fresh from online each run.

Usage:
  python3 scripts/download_scene_images.py plans/selected-topic.json [--count 1] [--min-width 640]

Behavior:
  - Reads `topic.title` and `topic.channel` from the plan as the base search query.
  - For each scene, builds a unique query by appending scene-specific keywords
    (bride, groom, mandap, ceremony, prasad, temple, festival, etc.) so no two
    scenes share the same visual.
  - Searches Bing Images (HTML scrape, no API key) then DuckDuckGo as fallback.
  - Downloads images to `assets/backgrounds/selected-topic/` named `scene-NN-1.jpg`.
  - Rejects duplicates by SHA-256 hash and images smaller than --min-width.
  - Updates `scene["image"]` in the plan JSON with the local path.
  - Skips YouTube thumbnail hosts unless --allow-thumbnails is passed (render_video
    requires local files; remote URLs will not render).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Optional

import requests

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Per-scene keyword suffixes appended to the base query so every scene gets a
# different visual. Cycles if there are more scenes than suffixes.
SCENE_KEYWORDS = [
    "bride", "groom", "wedding mandap", "ceremony", "prasad",
    "temple", "festival", "deity", "ritual", "celebration",
]

DEFAULT_EXCLUDE_HOSTS = ["i.ytimg.com", "img.youtube.com", "yt3.ggpht.com"]


def slugify(text: str, limit: int = 40) -> str:
    ascii_text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (ascii_text[:limit] or "topic").strip("-")


def bing_image_urls(query: str, limit: int = 20) -> list[str]:
    """Return original image URLs from a Bing Images search page."""
    urls: list[str] = []
    for first in (1, 36):
        if len(urls) >= limit:
            break
        try:
            resp = requests.get(
                "https://www.bing.com/images/search",
                params={"q": query, "form": "HDRSC2", "first": first, "adlt": "strict"},
                headers=HEADERS,
                timeout=20,
            )
            resp.raise_for_status()
        except requests.RequestException as error:
            print(f"  bing error: {error}")
            break
        for raw in re.findall(r'murl&quot;:&quot;(.*?)&quot;', resp.text):
            url = raw.replace("&amp;", "&")
            if url.startswith("http") and url not in urls:
                urls.append(url)
                if len(urls) >= limit:
                    break
        time.sleep(0.8)
    return urls


def duckduckgo_image_urls(query: str, limit: int = 20) -> list[str]:
    """Fallback image search via DuckDuckGo."""
    urls: list[str] = []
    try:
        resp = requests.get(
            "https://duckduckgo.com/html/",
            params={"q": query},
            headers=HEADERS,
            timeout=20,
        )
        resp.raise_for_status()
        for m in re.finditer(r'img src="([^"]+)"', resp.text):
            url = m.group(1)
            if url.startswith("http") and url not in urls:
                urls.append(url)
                if len(urls) >= limit:
                    break
    except requests.RequestException as error:
        print(f"  duckduckgo error: {error}")
    return urls


def dupe_filter(urls: list[str], exclude_hosts: list[str]) -> list[str]:
    """Drop tiny icons, duplicate assets, and excluded hosts."""
    kept: list[str] = []
    seen: set[str] = set()
    for url in urls:
        key = url.split("?")[0]
        if key in seen:
            continue
        if re.search(r"(sprite|favicon|logo_\d+x\d+|pixel\.gif)", url, re.I):
            continue
        host = urllib.parse.urlparse(url).netloc.lower()
        if any(host == bad or host.endswith("." + bad) for bad in exclude_hosts):
            continue
        seen.add(key)
        kept.append(url)
    return kept


def download(url: str, target: Path) -> Optional[Path]:
    """Download an image; return the written path when it decodes as an image."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=25, stream=True)
        if resp.status_code != 200:
            return None
        content_type = resp.headers.get("content-type", "")
        if "image" not in content_type:
            return None
        # Determine proper suffix based on actual content type
        if "webp" in content_type.lower():
            suffix = ".webp"
        elif "png" in content_type.lower():
            suffix = ".png"
        elif "gif" in content_type.lower():
            return None  # Skip GIFs
        else:
            suffix = ".jpg"
        target = target.with_suffix(suffix)
        data = b""
        for chunk in resp.iter_content(chunk_size=32768):
            data += chunk
            if len(data) > 12 * 1024 * 1024:
                return None
        if len(data) < 20_000:
            return None
        # Strip EXIF data to prevent ffmpeg errors with malformed metadata
        try:
            from PIL import Image
            from io import BytesIO
            img = Image.open(BytesIO(data))
            # Re-save without EXIF to clean the image
            clean = BytesIO()
            if img.mode in ('RGBA', 'P'):
                img.save(clean, format=img.format or 'PNG')
            else:
                img.save(clean, format=img.format or 'JPEG', quality=95)
            target.write_bytes(clean.getvalue())
            return target
        except ImportError:
            # PIL not available, write raw data
            target.write_bytes(data)
            return target
        except Exception:
            # If PIL fails to process, write raw data anyway
            target.write_bytes(data)
            return target
    except requests.RequestException as error:
        print(f"  download error: {error}")
        return None


def image_size(path: Path) -> Optional[tuple[int, int]]:
    """Read image dimensions with ffmpeg (no PIL dependency)."""
    import subprocess

    ffmpeg = ROOT / "bin" / "ffmpeg"
    binary = str(ffmpeg) if ffmpeg.exists() else "ffmpeg"
    try:
        result = subprocess.run(
            [binary, "-hide_banner", "-i", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        match = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", result.stderr)
        if not match:
            return None
        return int(match.group(1)), int(match.group(2))
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def pick_unique_image(
    query: str,
    out_dir: Path,
    index: int,
    existing_hashes: set[str],
    min_width: int,
    exclude_hosts: list[str],
) -> Optional[Path]:
    """Search and download one unique usable image for a scene."""
    candidates = dupe_filter(
        bing_image_urls(query, limit=20) or duckduckgo_image_urls(query, limit=20),
        exclude_hosts,
    )
    print(f"  {len(candidates)} candidates")

    for url in candidates:
        target = out_dir / f"scene-{index:02d}-1"
        path = download(url, target)
        if not path:
            continue
        digest = file_sha256(path)
        if digest in existing_hashes:
            print(f"  skip duplicate image: {url[:70]}")
            path.unlink(missing_ok=True)
            continue
        size = image_size(path)
        if not size or size[0] < min_width:
            print(f"  skip small/broken image {size}: {url[:70]}")
            path.unlink(missing_ok=True)
            continue
        existing_hashes.add(digest)
        print(f"  saved {path.relative_to(ROOT)} ({size[0]}x{size[1]})")
        return path
    return None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download unique topic-relevant images for every scene"
    )
    parser.add_argument("plan", type=Path, help="Plan JSON to update")
    parser.add_argument(
        "--count", type=int, default=1, help="Images per scene (currently 1 supported)"
    )
    parser.add_argument(
        "--min-width", type=int, default=640, help="Reject narrower images"
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="Image folder (default: assets/backgrounds/<topic-slug>)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write image paths into the plan",
    )
    parser.add_argument(
        "--exclude-hosts",
        default=",".join(DEFAULT_EXCLUDE_HOSTS),
        help="Comma-separated image hosts to skip",
    )
    parser.add_argument(
        "--allow-thumbnails",
        action="store_true",
        help="Do not skip YouTube thumbnail hosts",
    )
    parser.add_argument(
        "--queries",
        type=Path,
        help="Optional JSON array of per-scene search queries (overrides auto)",
    )
    args = parser.parse_args()

    exclude_hosts = [] if args.allow_thumbnails else [
        host.strip() for host in args.exclude_hosts.split(",") if host.strip()
    ]

    plan_path = args.plan if args.plan.is_absolute() else ROOT / args.plan
    if not plan_path.exists():
        print(f"Plan not found: {plan_path}", file=sys.stderr)
        return 1
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    topic = plan.get("topic", {})
    scenes = plan.get("scenes", [])
    if not scenes:
        print("Plan has no scenes.", file=sys.stderr)
        return 1

    base_query = f"{topic.get('title', '')} {topic.get('channel', '')}".strip()
    base_query = re.sub(r"\s+", " ", base_query)

    out_dir = args.out_dir or ROOT / "assets/backgrounds" / slugify(base_query)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    explicit = json.loads(args.queries.read_text(encoding="utf-8")) if args.queries else []
    print(f"Base query: {base_query}")
    print(f"Images folder: {out_dir.relative_to(ROOT)}\n")

    existing_hashes: set[str] = set()
    # Seed with hashes of any images already present so we don't re-download them
    # as duplicates across scenes.
    for img in out_dir.glob("scene-*-1.*"):
        try:
            existing_hashes.add(file_sha256(img))
        except OSError:
            pass

    for index, scene in enumerate(scenes, start=1):
        if index - 1 < len(explicit):
            query = explicit[index - 1]
        else:
            kw = SCENE_KEYWORDS[(index - 1) % len(SCENE_KEYWORDS)]
            query = f"{base_query} {kw}".strip()
        print(f"Scene {index}: '{query}'")
        path = pick_unique_image(
            query, out_dir, index, existing_hashes, args.min_width, exclude_hosts
        )
        if not path:
            print("  no unique image found; scene keeps existing background\n")
            continue
        if args.apply:
            scene["image"] = str(path.relative_to(ROOT))
            transform = scene.setdefault("transform", {})
            transform.setdefault("blur_background", True)
            transform.setdefault("ken_burns", {
                "enabled": True, "zoom_start": 1.0, "zoom_end": 1.12,
                "pan_x": 0.5, "pan_y": 0.5,
            })
        print()

    if args.apply:
        plan_path.write_text(
            json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"Updated plan: {plan_path}")
    else:
        print("Dry run: pass --apply to write the image paths into the plan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
