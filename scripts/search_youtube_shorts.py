#!/usr/bin/env python3
"""Search YouTube Shorts by keyword and download top N relevant shorts for reels.

Uses yt-dlp for searching (no API key required).
Can work with a plan JSON (like reel.json) to extract search keywords from scenes.
Downloads 3 videos max (1 per keyword), splits into 5s segments, assigns to scenes.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_video as dv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def slugify(text: str, limit: int = 40) -> str:
    ascii_text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (ascii_text[:limit] or "topic").strip("-")


def clean_title(title: str) -> str:
    parts = [p for p in re.split(r"[|:–—#]+", title) if p.strip()]
    base = max(parts, key=len) if parts else title
    words = [w for w in re.findall(r"[A-Za-z0-9']+", base)][:8]
    return " ".join(words) or "shorts"


def search_shorts(keyword: str, max_results: int = 1, cookies_from_browser: str = None, cookies_file: str = None) -> list[dict]:
    """Search YouTube for shorts matching keyword using yt-dlp."""
    import subprocess

    search_url = f"ytsearch{max_results * 4}:{keyword} shorts vertical"
    cmd = ["yt-dlp", "--flat-playlist", "--dump-json", search_url]
    
    if cookies_from_browser:
        cmd += ["--cookies-from-browser", cookies_from_browser]
    elif cookies_file:
        cmd += ["--cookies", cookies_file]
    
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)

    videos = []
    for line in result.stdout.strip().split("\n"):
        if line.strip():
            try:
                data = json.loads(line)
                duration = data.get("duration", 0)
                if duration and duration <= 90:
                    videos.append({
                        "url": f"https://youtube.com/shorts/{data['id']}",
                        "title": data.get("title", ""),
                        "duration": duration,
                        "view_count": data.get("view_count", 0),
                    })
            except json.JSONDecodeError:
                continue

    videos.sort(key=lambda v: v["duration"] if v["duration"] > 0 else float("inf"))
    return videos[:max_results]


def download_shorts(
    videos: list[dict],
    out_dir: Path,
    clip_seconds: float = 15.0,
    segment_seconds: float = 5.0,
    width: int = 1080,
    height: int = 1920,
    start_index: int = 1,
    cookies_from_browser: str = None,
    cookies_file: str = None,
) -> list[Path]:
    """Download and prepare shorts for reels (vertical, muted, trimmed).
    Each video is split into segment_seconds chunks.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    downloaded = []
    scene_counter = start_index

    for idx, video in enumerate(videos, start=1):
        url = video["url"]
        tmp_dir = Path(tempfile.mkdtemp(prefix="yt-short-"))

        try:
            raw = dv.download_youtube(
                url, tmp_dir, start_time=0, end_time=clip_seconds,
                cookies_from_browser=cookies_from_browser,
                cookies_file=cookies_file
            )
            
            ffmpeg_bin = dv.ffmpeg_bin()
            import subprocess
            probe = subprocess.run(
                [ffmpeg_bin, "-v", "error", "-show_entries", "format=duration", 
                 "-of", "default=noprint_wrappers=1:nokey=1", str(raw)],
                capture_output=True, text=True
            )
            actual_duration = float(probe.stdout.strip()) if probe.stdout.strip() else clip_seconds
            
            num_segments = int(actual_duration / segment_seconds) + (1 if actual_duration % segment_seconds > 0 else 0)
            
            for seg_idx in range(num_segments):
                seg_start = seg_idx * segment_seconds
                seg_end = min(seg_start + segment_seconds, actual_duration)
                if seg_start >= actual_duration:
                    break
                    
                out_file = out_dir / f"scene-{scene_counter:02d}.mp4"
                seg_duration = seg_end - seg_start
                
                dv.prep_clip(raw, out_file, seg_duration, width, height, keep_audio=False, start_time=seg_start)
                if out_file.exists():
                    downloaded.append(out_file)
                    print(f"  [{scene_counter}] Saved: {out_file.relative_to(ROOT)} ({out_file.stat().st_size // 1024} KB) [{seg_start:.1f}s-{seg_end:.1f}s]")
                    scene_counter += 1
                else:
                    print(f"  [{scene_counter}] Failed: no output for segment {seg_idx} of {url}")
                    
        except Exception as e:
            print(f"  [{idx}] Error downloading {url}: {e}")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return downloaded


def extract_keywords_from_plan(plan: dict, max_keywords: int = 3) -> list[str]:
    """Extract search keywords from plan scenes (max 3)."""
    keywords = []
    scenes = plan.get("scenes", [])

    for scene in scenes:
        if len(keywords) >= max_keywords:
            break
        if scene.get("video_query"):
            keywords.append(scene["video_query"])
        elif scene.get("image_query"):
            keywords.append(scene["image_query"])
        elif scene.get("text"):
            keywords.append(scene["text"][:50])

    if not keywords:
        topic_title = plan.get("topic", {}).get("title", "")
        if topic_title:
            keywords.append(clean_title(topic_title))

    topic_title = plan.get("topic", {}).get("title", "").lower()
    if any(term in topic_title for term in ["cricket", "t20", "six", "innings", "chase", "wicket"]):
        cricket_terms = ["cricket six", "cricket highlights", "cricket shots", "t20 cricket", "cricket celebration"]
        for term in cricket_terms:
            if len(keywords) >= max_keywords:
                break
            if term not in " ".join(keywords).lower():
                keywords.append(term)

    return keywords[:max_keywords]


def main() -> int:
    parser = argparse.ArgumentParser(description="Search and download YouTube Shorts by keyword or from a plan JSON")
    parser.add_argument("keyword_or_plan", nargs="?", help="Search keyword OR path to plan JSON (e.g., plans/reel.json)")
    parser.add_argument("--max-results", type=int, default=1, help="Number of videos per keyword (default: 1)")
    parser.add_argument("--seconds", type=float, default=15.0, help="Clip length in seconds (default: 15)")
    parser.add_argument("--segment-seconds", type=float, default=5.0, help="Segment length in seconds (default: 5)")
    parser.add_argument("--max-keywords", type=int, default=3, help="Max keywords from plan (default: 3)")
    parser.add_argument("--width", type=int, default=1080, help="Target width (default: 1080)")
    parser.add_argument("--height", type=int, default=1920, help="Target height (default: 1920)")
    parser.add_argument("--out-dir", type=Path, help="Output directory (default: assets/videos/<keyword_or_slug>)")
    parser.add_argument("--plan", action="store_true", help="Treat first argument as plan JSON path")
    parser.add_argument("--apply", action="store_true", help="Update plan with video paths")
    parser.add_argument("--cookies-from-browser", choices=["chrome", "firefox", "safari", "edge"],
                        help="Extract cookies from browser for YouTube auth")
    parser.add_argument("--cookies-file", type=Path, help="Path to cookies.txt file for YouTube auth")
    args = parser.parse_args()

    if not args.keyword_or_plan:
        parser.error("Provide a search keyword or plan JSON path (with --plan)")

    if args.plan or args.keyword_or_plan.endswith(".json"):
        plan_path = Path(args.keyword_or_plan)
        if not plan_path.is_absolute():
            plan_path = ROOT / plan_path
        if not plan_path.exists():
            print(f"Plan not found: {plan_path}", file=sys.stderr)
            return 1
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        keywords = extract_keywords_from_plan(plan, max_keywords=args.max_keywords)
        if not keywords:
            print("No keywords found in plan", file=sys.stderr)
            return 1
        base_slug = slugify(plan.get("topic", {}).get("title", plan_path.stem))
    else:
        keywords = [args.keyword_or_plan]
        plan = None
        base_slug = slugify(args.keyword_or_plan)

    out_dir = args.out_dir or ROOT / "assets/videos" / base_slug
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir

    total_downloaded = 0
    scene_counter = 1
    scene_to_segment = {}  # Map scene index to list of segment paths
    
    for kw_idx, keyword in enumerate(keywords, 1):
        print(f"\nKeyword {kw_idx}/{len(keywords)}: '{keyword}'")
        videos = search_shorts(
            keyword, args.max_results,
            cookies_from_browser=args.cookies_from_browser,
            cookies_file=str(args.cookies_file) if args.cookies_file else None
        )

        if not videos:
            broader_terms = []
            if "cricket" in keyword.lower():
                broader_terms = ["cricket six", "cricket shots", "cricket highlights", "t20 cricket"]
            elif "football" in keyword.lower() or "soccer" in keyword.lower():
                broader_terms = ["football goals", "soccer highlights", "football skills"]
            elif "basketball" in keyword.lower():
                broader_terms = ["basketball highlights", "nba dunks", "basketball skills"]
            
            for broad_term in broader_terms:
                print(f"  No results for '{keyword}', trying '{broad_term}'...")
                videos = search_shorts(
                    broad_term, args.max_results,
                    cookies_from_browser=args.cookies_from_browser,
                    cookies_file=str(args.cookies_file) if args.cookies_file else None
                )
                if videos:
                    break

        if not videos:
            print("  No shorts found.")
            continue

        print(f"  Found {len(videos)} shorts, downloading...")
        downloaded = download_shorts(
            videos, out_dir, args.seconds, args.segment_seconds, args.width, args.height,
            start_index=scene_counter,
            cookies_from_browser=args.cookies_from_browser,
            cookies_file=str(args.cookies_file) if args.cookies_file else None
        )
        total_downloaded += len(downloaded)
        
        # Distribute segments across scenes: first keyword -> scene 1, second -> scene 2, etc.
        if plan and args.apply:
            for seg_idx, video_path in enumerate(downloaded):
                scene_idx = kw_idx - 1  # 0-based: keyword 1 -> scene 0, keyword 2 -> scene 1
                if scene_idx < len(plan.get("scenes", [])):
                    if scene_idx not in scene_to_segment:
                        scene_to_segment[scene_idx] = []
                    scene_to_segment[scene_idx].append(str(video_path.relative_to(ROOT)))
        
        scene_counter += len(downloaded)

    if plan and args.apply:
        scenes = plan.get("scenes", [])
        for scene_idx, video_paths in scene_to_segment.items():
            if scene_idx < len(scenes) and video_paths:
                scenes[scene_idx]["video"] = video_paths[0]
                transform = scenes[scene_idx].setdefault("transform", {})
                transform["fit"] = "cover"
                transform.pop("rotate_images", None)
        
        # Save video search keywords to plan
        plan["video_keywords"] = keywords
        
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nUpdated plan: {plan_path}")

    print(f"\nTotal downloaded: {total_downloaded} segments to {out_dir.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())