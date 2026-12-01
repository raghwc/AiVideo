#!/usr/bin/env python3
"""Download one topic-relevant image per scene and attach it to a video plan.

Image source order:
  1. Bing Images (HTML scrape, no API key)
  2. DuckDuckGo Images (HTML scrape, no API key)
  3. The topic's own YouTube thumbnail

Usage:
  python3 scripts/fetch_scene_images.py plans/selected-topic.json --count 1 --apply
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
STOPWORDS = {
    "the", "and", "for", "with", "from", "official", "video", "full", "new",
    "my", "first", "day", "in", "of", "a", "an", "to", "on", "at", "is",
}
# YouTube thumbnail hosts usually return covers with baked-in text and channel
# logos, which look bad behind our own captions.
DEFAULT_EXCLUDE_HOSTS = ["i.ytimg.com", "img.youtube.com", "yt3.ggpht.com"]


def slugify(text: str, limit: int = 40) -> str:
    ascii_text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (ascii_text[:limit] or "topic").strip("-")


def clean_title(title: str) -> str:
    """Turn a YouTube title into a short search query."""
    parts = [p for p in re.split(r"[|:–—#]+", title) if p.strip()]
    base = max(parts, key=len) if parts else title
    words = [w for w in re.findall(r"[A-Za-z0-9'][A-Za-z0-9']*", base) if w.lower() not in STOPWORDS]
    return " ".join(words[:8]) or "trending topic"


def bing_image_urls(query: str, limit: int = 12) -> list[str]:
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


def download(url: str, target: Path) -> Path | None:
    """Download an image; return the written path when it decodes as an image."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=25, stream=True)
        if resp.status_code != 200:
            return None
        content_type = resp.headers.get("content-type", "")
        if "image" not in content_type:
            return None
        suffix = ".png" if "png" in content_type else ".jpg"
        target = target.with_suffix(suffix)
        data = b""
        for chunk in resp.iter_content(chunk_size=32768):
            data += chunk
            if len(data) > 12 * 1024 * 1024:
                return None
        if len(data) < 20_000:
            return None
        target.write_bytes(data)
        return target
    except requests.RequestException as error:
        print(f"  download error: {error}")
        return None


def image_size(path: Path) -> tuple[int, int] | None:
    """Read image dimensions with the bundled ffmpeg (no PIL dependency)."""
    import subprocess

    ffmpeg = ROOT / "bin" / "ffmpeg"
    binary = str(ffmpeg) if ffmpeg.exists() else "ffmpeg"
    result = subprocess.run([binary, "-hide_banner", "-i", str(path)],
                            capture_output=True, text=True)
    match = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", result.stderr)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def pick_images(query: str, out_dir: Path, index: int, count: int,
                min_width: int = 480, exclude_hosts: list[str] | None = None) -> list[Path]:
    """Search and download up to `count` usable images for one scene."""
    candidates = dupe_filter(bing_image_urls(query, limit=20), exclude_hosts or [])
    print(f"  {len(candidates)} candidates")

    chosen: list[Path] = []
    hashes: set[str] = set()
    for url in candidates:
        if len(chosen) >= count:
            break
        target = out_dir / f"scene-{index:02d}-{len(chosen) + 1}"
        path = download(url, target)
        if not path:
            continue
        digest = hashlib.md5(path.read_bytes()).hexdigest()
        if digest in hashes:
            path.unlink(missing_ok=True)
            continue
        size = image_size(path)
        if not size or size[0] < min_width:
            print(f"  skip small/broken image {size}: {url[:70]}")
            path.unlink(missing_ok=True)
            continue
        hashes.add(digest)
        chosen.append(path)
        print(f"  saved {path.relative_to(ROOT)} ({size[0]}x{size[1]})")
    return chosen


def fetch_topic_thumbnail(topic: dict, target: Path) -> Path | None:
    url = topic.get("thumbnail") or ""
    if not url and topic.get("video_id"):
        url = f"https://i.ytimg.com/vi/{topic['video_id']}/maxresdefault.jpg"
    if not url:
        return None
    return download(url, target)


def main() -> int:
    parser = argparse.ArgumentParser(description="Attach one web image per scene")
    parser.add_argument("plan", type=Path, help="Plan JSON to update")
    parser.add_argument("--count", type=int, default=1, help="Images per scene")
    parser.add_argument("--min-width", type=int, default=640, help="Reject narrower images")
    parser.add_argument("--out-dir", type=Path, help="Image folder (default: assets/backgrounds/<slug>)")
    parser.add_argument("--apply", action="store_true", help="Write image paths into the plan")
    parser.add_argument("--queries", type=Path, help="Optional JSON array of per-scene queries")
    parser.add_argument("--exclude-hosts", default=",".join(DEFAULT_EXCLUDE_HOSTS),
                        help="Comma-separated image hosts to skip")
    parser.add_argument("--allow-thumbnails", action="store_true",
                        help="Do not skip YouTube thumbnail hosts")
    parser.add_argument("--only", help="Comma-separated scene numbers to refetch, e.g. 2,4")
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

    base_query = clean_title(topic.get("title", ""))
    channel = topic.get("channel", "")
    out_dir = args.out_dir or ROOT / "assets/backgrounds" / slugify(base_query)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    explicit = json.loads(args.queries.read_text(encoding="utf-8")) if args.queries else []
    print(f"Base query: {base_query}")
    print(f"Images folder: {out_dir.relative_to(ROOT)}\n")

    only = {int(x) for x in args.only.split(",") if x.strip()} if args.only else None

    for index, scene in enumerate(scenes, start=1):
        if only and index not in only:
            continue
        query = scene.get("image_query") or (explicit[index - 1] if index - 1 < len(explicit) else "")
        if not query:
            query = f"{base_query} {channel}".strip() if index == 1 else base_query
        print(f"Scene {index}: '{query}'")
        images = pick_images(query, out_dir, index, args.count, args.min_width, exclude_hosts)
        if not images:
            print("  falling back to the topic thumbnail")
            thumb = fetch_topic_thumbnail(topic, out_dir / f"scene-{index:02d}-thumb")
            images = [thumb] if thumb else []
        if not images:
            print("  no image found; scene keeps its color background")
            continue
        if args.apply:
            scene["image"] = str(images[0].relative_to(ROOT))
            transform = scene.setdefault("transform", {})
            transform.setdefault("blur_background", True)
            transform.setdefault("ken_burns", {
                "enabled": True, "zoom_start": 1.0, "zoom_end": 1.12,
                "pan_x": 0.5, "pan_y": 0.5,
            })
        print()

    if args.apply:
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Updated plan: {plan_path}")
    else:
        print("Dry run: pass --apply to write the image paths into the plan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
