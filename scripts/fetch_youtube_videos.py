#!/usr/bin/env python3
"""Attach a YouTube/Instagram clip to each scene of a plan (per scene), then prep it as a
reels background (trim, crop to vertical, mute audio).

Use only videos you own or that are clearly licensed for reuse (e.g. your own
channel, Creative Commons, official broadcasters). Downloading arbitrary videos
may violate Terms and copyright.

Per-scene source (highest priority first):
  1. scene["source_video_urls"]  - array of URLs or objects to try in order
     Each entry can be:
       - String: "https://youtube.com/watch?v=xxx"
       - Object: {"url": "https://...", "start": 30, "end": 45}
  2. scene["youtube_url"]  in the plan (legacy single URL)
  3. a mapping passed with --urls  (e.g. {"1": "https://...", "5": "https://..."})

Usage:
  python3 scripts/fetch_youtube_videos.py plans/reel.json --seconds 5 --apply
  python3 scripts/fetch_youtube_videos.py plans/reel.json --urls yt-map.json --apply

yt-map.json example:
  { "1": "https://youtu.be/xxxx", "5": "https://youtu.be/yyyy" }
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_video as dv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Attach one YouTube clip per scene")
    parser.add_argument("plan", type=Path, help="Plan JSON to update")
    parser.add_argument("--urls", type=Path,
                        help='JSON mapping of scene number -> YouTube URL, e.g. {"5": "url"}')
    parser.add_argument("--seconds", type=float, default=5.0,
                        help="Clip length in seconds (default 5)")
    parser.add_argument("--width", type=int, help="Target width (default: plan width)")
    parser.add_argument("--height", type=int, help="Target height (default: plan height)")
    parser.add_argument("--out-dir", type=Path,
                        help="Video folder (default: assets/videos/<plan-slug>)")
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

    urls_map: dict[str, str] = {}
    if args.urls:
        urls_path = args.urls if args.urls.is_absolute() else ROOT / args.urls
        urls_map = json.loads(urls_path.read_text(encoding="utf-8"))

    width = args.width or int(plan.get("width", 1080))
    height = args.height or int(plan.get("height", 1920))
    out_dir = args.out_dir or ROOT / "assets/videos" / plan_path.stem
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    only = {int(x) for x in args.only.split(",") if x.strip()} if args.only else None
    found = 0
    for index, scene in enumerate(scenes, start=1):
        if only and index not in only:
            continue

        # Build list of video sources to try (priority order)
        sources_to_try = []
        # 1. source_video_urls array (new, supports multiple URLs per scene with optional time ranges)
        if scene.get("source_video_urls"):
            for entry in scene["source_video_urls"]:
                if isinstance(entry, str):
                    sources_to_try.append({"url": entry, "start": None, "end": None})
                elif isinstance(entry, dict):
                    sources_to_try.append({
                        "url": entry.get("url"),
                        "start": entry.get("start"),
                        "end": entry.get("end")
                    })
        # 2. Legacy single youtube_url
        if scene.get("youtube_url"):
            sources_to_try.append({"url": scene["youtube_url"], "start": None, "end": None})
        # 3. URL mapping from --urls argument
        if str(index) in urls_map:
            sources_to_try.append({"url": urls_map[str(index)], "start": None, "end": None})
        elif index in urls_map:
            sources_to_try.append({"url": urls_map[index], "start": None, "end": None})

        # Filter out entries without URL
        sources_to_try = [s for s in sources_to_try if s.get("url")]

        if not sources_to_try:
            continue

        print(f"Scene {index}: trying {len(sources_to_try)} source(s)")
        out_file = out_dir / f"scene-{index:02d}.mp4"
        success = False

        for src_idx, source in enumerate(sources_to_try):
            url = source["url"]
            start = source["start"]
            end = source["end"]
            time_info = f" [{start}s-{end}s]" if start is not None or end is not None else ""
            print(f"  [{src_idx+1}/{len(sources_to_try)}] {url}{time_info}")
            tmp_dir = Path(tempfile.mkdtemp(prefix="yt-scene-"))
            try:
                try:
                    raw = dv.download_youtube(url, tmp_dir, start_time=start or 0, end_time=end)
                    dv.prep_clip(raw, out_file, args.seconds, width, height, keep_audio=False)
                except Exception as error:  # noqa: BLE001
                    print(f"    failed: {error}")
                    continue
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)

            if out_file.exists():
                success = True
                break
            else:
                print("    no output produced; trying next source")

        if not success:
            print("  all sources failed; scene unchanged")
            continue

        found += 1
        print(f"  saved {out_file.relative_to(ROOT)} ({out_file.stat().st_size // 1024} KB)")
        if args.apply:
            scene["video"] = str(out_file.relative_to(ROOT))
            transform = scene.setdefault("transform", {})
            transform["fit"] = "cover"
            transform.pop("rotate_images", None)
        print()

    if args.apply:
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
        print(f"Updated plan: {plan_path} ({found} YouTube backgrounds attached)")
    else:
        print("Dry run: pass --apply to write video paths into the plan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())