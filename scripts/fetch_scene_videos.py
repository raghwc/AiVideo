#!/usr/bin/env python3
"""Find and download text-free stock video clips (one per scene) and attach them
to a video plan.

Unlike images, we only use stock-footage sources (Pexels, Coverr) whose raw clips
have no burned-in text, logos, or watermarks, so they sit cleanly behind captions.

Source order:
  1. Pexels API (only if PEXELS_API_KEY is set) — best quality, portrait-aware
  2. Coverr (keyless, query-relevant, HD variants)

Stock-footage sources only: their raw clips have no burned-in text, captions,
logos, or watermarks, so they sit cleanly behind the scene's own caption.

Each clip is trimmed to N seconds and cropped to the target reel size (default
1080x1920) with no audio, then written to assets/videos/scene-NN.mp4.

Usage:
  python3 scripts/fetch_scene_videos.py plans/reels-plan.json --seconds 5 --apply
  PEXELS_API_KEY=... python3 scripts/fetch_scene_videos.py plans/reels-plan.json --apply
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

import requests

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv() -> None:
    """Load KEY=VALUE pairs from a local .env into os.environ (no override)."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv()

HEADERS = {
    "User-Agent": (
        "Mozilla/5 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def slugify(text: str, limit: int = 40) -> str:
    ascii_text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (ascii_text[:limit] or "topic").strip("-")


def clean_title(title: str) -> str:
    parts = [p for p in re.split(r"[|:–—#]+", title) if p.strip()]
    base = max(parts, key=len) if parts else title
    words = [w for w in re.findall(r"[A-Za-z0-9']+", base)][:8]
    return " ".join(words) or "stock footage"


def ffmpeg_bin() -> str:
    local = ROOT / "bin" / "ffmpeg"
    if local.exists():
        return str(local)
    found = shutil.which("ffmpeg")
    if not found:
        raise RuntimeError("'ffmpeg' not found")
    return found


def pexels_api_urls(query: str, orientation: str, per_page: int = 15) -> list[str]:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return []
    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": query, "orientation": orientation,
                    "size": "medium", "per_page": per_page},
            headers={"Authorization": key},
            timeout=25,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as error:
        print(f"  pexels api error: {error}")
        return []

    urls: list[str] = []
    for video in data.get("videos", []):
        files = [f for f in video.get("video_files", [])
                 if f.get("file_type") == "video/mp4" and f.get("link")]
        if not files:
            continue
        # Prefer HD/portrait-ish, then the largest <= 1920 height.
        def score(f):
            h = f.get("height") or 0
            w = f.get("width") or 0
            return (h <= 1920, h >= 1280, h)
        files.sort(key=score, reverse=True)
        urls.append(files[0]["link"])
    return urls


COVERR_JUNK = ("paywall", "subscription", "modal", "ai-generation",
               "gen-3", "gen-2", "temp-coverr", "atom-3", "gen-3-alpha")


def coverr_urls(query: str) -> list[str]:
    """Keyless Coverr search -> query-relevant mp4 links (HD variants first).

    Coverr's /s?q= endpoint is query-sensitive, unlike Mixkit which ignores the
    query and returns the same first clip for everything.
    """
    try:
        resp = requests.get("https://coverr.co/s", params={"q": query},
                            headers=HEADERS, timeout=25)
        resp.raise_for_status()
    except requests.RequestException as error:
        print(f"  coverr error: {error}")
        return []
    raw = re.findall(r"https://cdn\.coverr\.co/videos/[^\"'\\]+?\.mp4", resp.text)
    raw = [u for u in raw if not any(j in u.lower() for j in COVERR_JUNK)]
    return _expand_hd(raw, "/360p.mp4")


def _expand_hd(urls: list[str], lowres_token: str) -> list[str]:
    """Return [1080, 720, original] variants for each link, de-duplicated.

    A missing resolution returns 404 at download time and the caller falls back
    to the next candidate, so listing them speculatively is safe.
    """
    seen: set[str] = set()
    out: list[str] = []
    for url in urls:
        if lowres_token not in url:
            variants = [url]
        else:
            stem = url[: -len(lowres_token)]
            if lowres_token == "-360.mp4":
                variants = [stem + "-1080.mp4", stem + "-720.mp4", url]
            else:  # "/360p.mp4"
                variants = [stem + "/1080p.mp4", stem + "/720p.mp4", url]
        for variant in variants:
            if variant not in seen:
                seen.add(variant)
                out.append(variant)
    return out


def candidates(query: str, orientation: str) -> list[str]:
    urls: list[str] = []
    urls += pexels_api_urls(query, orientation)   # if PEXELS_API_KEY is set
    urls += coverr_urls(query)                     # keyless, query-relevant
    # De-dupe, keep order.
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def download_and_prep(url: str, out_path: Path, seconds: float,
                      width: int, height: int) -> Path | None:
    """Download a clip and encode it to a cropped, trimmed reel background."""
    ffmpeg = ffmpeg_bin()
    tmp_dir = Path(tempfile.mkdtemp(prefix="fetch-vid-"))
    raw = tmp_dir / "src.mp4"
    try:
        try:
            with requests.get(url, headers=HEADERS, timeout=120, stream=True) as resp:
                if resp.status_code != 200:
                    return None
                ctype = resp.headers.get("content-type", "")
                if "video" not in ctype and not url.lower().split("?")[0].endswith((".mp4", ".webm", ".mov")):
                    return None
                with open(raw, "wb") as handle:
                    for chunk in resp.iter_content(chunk_size=1 << 16):
                        handle.write(chunk)
        except requests.RequestException as error:
            print(f"  download error: {error}")
            return None

        if raw.stat().st_size < 100_000:
            return None

        vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
              f"crop={width}:{height},setsar=1")
        cmd = [ffmpeg, "-y"]
        if seconds and seconds > 0:
            cmd += ["-t", str(seconds)]
        cmd += ["-i", str(raw), "-vf", vf, "-r", "30", "-an",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]
        subprocess.run(cmd, check=True, capture_output=True)
        return out_path if out_path.exists() else None
    except subprocess.CalledProcessError:
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Attach one stock video per scene")
    parser.add_argument("plan", type=Path, help="Plan JSON to update")
    parser.add_argument("--seconds", type=float, default=5.0,
                        help="Clip length in seconds (default 5)")
    parser.add_argument("--width", type=int, help="Target width (default: plan width)")
    parser.add_argument("--height", type=int, help="Target height (default: plan height)")
    parser.add_argument("--orientation", default="portrait",
                        choices=["portrait", "landscape", "square"],
                        help="Pexels orientation preference (default portrait)")
    parser.add_argument("--out-dir", type=Path,
                        help="Video folder (default: assets/videos/<slug>)")
    parser.add_argument("--apply", action="store_true",
                        help="Write video paths into the plan")
    parser.add_argument("--only", help="Comma-separated scene numbers, e.g. 2,4")
    args = parser.parse_args()

    plan_path = args.plan if args.plan.is_absolute() else ROOT / args.plan
    if not plan_path.exists():
        print(f"Plan not found: {plan_path}", file=sys.stderr)
        return 1
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    scenes = plan.get("scenes", [])
    if not scenes:
        print("Plan has no scenes.", file=sys.stderr)
        return 1

    width = args.width or int(plan.get("width", 1080))
    height = args.height or int(plan.get("height", 1920))
    base_query = clean_title(plan.get("topic", {}).get("title", ""))
    out_dir = args.out_dir or ROOT / "assets/videos" / slugify(base_query)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if not os.environ.get("PEXELS_API_KEY"):
        print("No PEXELS_API_KEY set — using keyless Coverr (query-relevant, text-free).")
    print(f"Base query: {base_query}")
    print(f"Videos folder: {out_dir.relative_to(ROOT)}\n")

    only = {int(x) for x in args.only.split(",") if x.strip()} if args.only else None
    found = 0
    used: set[str] = set()   # don't reuse the same clip across scenes
    for index, scene in enumerate(scenes, start=1):
        if only and index not in only:
            continue
        query = scene.get("video_query") or scene.get("image_query") or base_query
        print(f"Scene {index}: '{query}'")
        urls = candidates(query, args.orientation)
        if not urls:
            print("  no clips found; scene keeps its current background")
            continue
        out_file = out_dir / f"scene-{index:02d}.mp4"
        saved = None
        chosen_url = None
        for url in urls[:10]:
            if url in used:
                continue
            print(f"  trying {url[:80]}")
            saved = download_and_prep(url, out_file, args.seconds, width, height)
            if saved:
                chosen_url = url
                break
        if not saved:
            print("  no usable clip; scene keeps its current background")
            continue
        if chosen_url:
            used.add(chosen_url)
        found += 1
        print(f"  saved {saved.relative_to(ROOT)} ({saved.stat().st_size // 1024} KB)")
        if args.apply:
            scene["video"] = str(saved.relative_to(ROOT))
            transform = scene.setdefault("transform", {})
            transform["fit"] = "cover"
            transform.pop("rotate_images", None)
        print()

    if args.apply:
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
        print(f"Updated plan: {plan_path} ({found} video backgrounds attached)")
    else:
        print("Dry run: pass --apply to write video paths into the plan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())