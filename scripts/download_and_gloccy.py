#!/usr/bin/env python3
"""Download reels from Instagram/YouTube and apply glossy/gloccy effects.

Usage:
  python3 scripts/download_and_gloccy.py <url> [--out PATH] [--preset PRESET]
                                        [--seconds N] [--keep-audio]

Presets:
  glossy      - High contrast, saturated, vignette, sharpen (default)
  cinematic   - Teal-orange grade, film grain, letterbox
  vibrant     - Boosted saturation, warm tones, glow
  cool        - Blue tones, high contrast, crisp
  vintage     - Sepia, film grain, vignette, fade
  neon        - Cyberpunk colors, high saturation, glow edges

Examples:
  python3 scripts/download_and_gloccy.py "https://www.instagram.com/reel/XXXX"
  python3 scripts/download_and_gloccy.py "https://youtube.com/shorts/XXXX" --preset cinematic
  python3 scripts/download_and_gloccy.py "https://instagram.com/reel/XXXX" --out assets/videos/my_reel.mp4
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]

YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "m.youtube.com", "music.youtube.com", "youtube.com/shorts")
INSTAGRAM_HOSTS = ("instagram.com", "www.instagram.com")
TIKTOK_HOSTS = ("tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com")
SOCIAL_HOSTS = YOUTUBE_HOSTS + INSTAGRAM_HOSTS + TIKTOK_HOSTS

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}

GLOCY_PRESETS = {
    "glossy": {
        "description": "High contrast, saturated, vignette, sharpen - modern glossy look",
        "eq": "contrast=1.2:saturation=1.3:brightness=0.05:gamma=0.95",
        "vignette": "PI/4",
        "sharpen": "unsharp=5:5:1.5:5:5:0.5",
        "curves": "m=0.0/0.0 0.5/0.55 1.0/1.0",
    },
    "cinematic": {
        "description": "Teal-orange grade, film grain, letterbox bars",
        "eq": "contrast=1.15:saturation=1.1:brightness=-0.02:gamma=1.0",
        "vignette": "PI/3",
        "colorgrade": "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131:0",
        "film_grain": "noise=alls=10:allf=t+u",
        "letterbox": True,
    },
    "vibrant": {
        "description": "Boosted saturation, warm tones, subtle glow",
        "eq": "contrast=1.1:saturation=1.5:brightness=0.03:gamma=0.95",
        "vignette": "PI/5",
        "curves": "m=0.0/0.0 0.4/0.5 1.0/1.0",
        "glow": "gblur=sigma=3",
    },
    "cool": {
        "description": "Blue tones, high contrast, crisp clean look",
        "eq": "contrast=1.25:saturation=0.9:brightness=0.0:gamma=0.9",
        "colorbalance": "bs=-0.1:gs=-0.05:rs=-0.15:bm=-0.05:gm=0.0:rm=0.05:bh=0.1:gh=0.05:rh=0.1",
        "vignette": "PI/6",
        "sharpen": "unsharp=3:3:1.0:3:3:0.3",
    },
    "vintage": {
        "description": "Sepia, film grain, vignette, faded film look",
        "eq": "contrast=0.9:saturation=0.6:brightness=0.05:gamma=1.1",
        "colorgrade": "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131:0",
        "curves": "m=0.0/0.05 0.5/0.5 1.0/0.95",
        "film_grain": "noise=alls=15:allf=t+u",
        "vignette": "PI/3.5",
    },
    "neon": {
        "description": "Cyberpunk colors, high saturation, glowing edges",
        "eq": "contrast=1.3:saturation=1.6:brightness=0.0:gamma=0.85",
        "colorbalance": "bs=-0.2:gs=0.1:rs=0.2:bm=-0.1:gm=0.05:rm=0.15:bh=0.0:gh=0.1:rh=0.2",
        "vignette": "PI/4",
        "sharpen": "unsharp=5:5:2.0:5:5:1.0",
        "glow": "gblur=sigma=5",
    },
}


def ffmpeg_bin() -> str:
    local = ROOT / "bin" / "ffmpeg"
    if local.exists():
        return str(local)
    found = shutil.which("ffmpeg")
    if not found:
        raise RuntimeError("'ffmpeg' not found. Install it or provide bin/ffmpeg.")
    return found


def ffprobe_bin() -> str:
    local = ROOT / "bin" / "ffprobe"
    if local.exists():
        return str(local)
    found = shutil.which("ffprobe")
    if not found:
        raise RuntimeError("'ffprobe' not found. Install ffmpeg.")
    return found


def extract_video_info(url: str, cookies_from_browser: str = None, cookies_file: str = None) -> dict:
    """Extract video metadata (title, description, etc.) using yt-dlp."""
    try:
        import yt_dlp
    except ImportError:
        return {}
    
    ffmpeg_dir = str((ROOT / "bin").resolve()) if (ROOT / "bin" / "ffmpeg").exists() else None
    
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
    }
    if ffmpeg_dir:
        opts["ffmpeg_location"] = ffmpeg_dir
    if cookies_from_browser:
        opts["cookies_from_browser"] = (cookies_from_browser,)
    elif cookies_file:
        opts["cookiefile"] = cookies_file
    
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return {
                "title": info.get("title", "Unknown"),
                "description": info.get("description", "")[:500] if info.get("description") else "",
                "uploader": info.get("uploader", "Unknown"),
                "duration": info.get("duration", 0),
                "view_count": info.get("view_count", 0),
                "upload_date": info.get("upload_date", ""),
            }
    except Exception:
        return {}


def format_metadata(info: dict) -> str:
    """Format video metadata for terminal display."""
    if not info:
        return ""
    
    lines = []
    lines.append("┌" + "─" * 60 + "┐")
    if info.get("title"):
        lines.append(f"│ Title:       {info['title'][:56]}")
    if info.get("uploader"):
        lines.append(f"│ Channel:     {info['uploader'][:56]}")
    if info.get("duration"):
        mins, secs = divmod(info['duration'], 60)
        hours, mins = divmod(mins, 60)
        if hours > 0:
            dur_str = f"{hours}h {mins}m {secs}s"
        else:
            dur_str = f"{mins}m {secs}s"
        lines.append(f"│ Duration:    {dur_str}")
    if info.get("view_count"):
        lines.append(f"│ Views:       {info['view_count']:,}")
    if info.get("upload_date"):
        try:
            from datetime import datetime
            dt = datetime.strptime(info['upload_date'], "%Y%m%d")
            lines.append(f"│ Uploaded:    {dt.strftime('%Y-%m-%d')}")
        except:
            pass
    if info.get("description"):
        desc = info['description'][:120].replace('\n', ' ')
        lines.append(f"│ Description: {desc}")
    lines.append("└" + "─" * 60 + "┘")
    return "\n".join(lines)


def is_social_media(url: str) -> bool:
    return any(host in url for host in SOCIAL_HOSTS)


def download_direct(url: str, dest: Path) -> None:
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError, URLError
    
    print(f"Downloading {url}")
    request = Request(url, headers=HEADERS)
    try:
        with urlopen(request, timeout=120) as response, open(dest, "wb") as out:
            shutil.copyfileobj(response, out)
    except HTTPError as error:
        raise RuntimeError(f"HTTP {error.code} while downloading: {url}") from error
    except URLError as error:
        raise RuntimeError(f"Could not download: {error.reason}") from error
    print(f"Downloaded {dest.name} ({dest.stat().st_size / (1024 * 1024):.1f} MB)")


def download_youtube(url: str, out_dir: Path, cookies_from_browser: str = None, cookies_file: str = None) -> tuple[Path, dict]:
    try:
        import yt_dlp
    except ImportError as error:
        raise RuntimeError(
            "yt-dlp is required for social media URLs. Install with: pip install yt-dlp"
        ) from error

    ffmpeg_dir = str((ROOT / "bin").resolve()) if (ROOT / "bin" / "ffmpeg").exists() else None
    
    # Extract video metadata
    info = extract_video_info(url, cookies_from_browser, cookies_file)
    
    player_clients = ["web_embedded", "web", "mweb", "tvhtml5"]
    
    for client in player_clients:
        format_spec = "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b"
        
        opts = {
            "outtmpl": str(out_dir / "src.%(ext)s"),
            "format": format_spec,
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
            "extractor_args": {"youtube": {"player_client": [client]}},
        }
        if ffmpeg_dir:
            opts["ffmpeg_location"] = ffmpeg_dir

        if cookies_from_browser:
            opts["cookies_from_browser"] = (cookies_from_browser,)
        elif cookies_file:
            opts["cookiefile"] = cookies_file

        print(f"Downloading social media video (client={client}): {url}")
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            
            for ext in ("mp4", "mkv", "webm", "mov"):
                candidate = out_dir / f"src.{ext}"
                if candidate.exists():
                    print(f"Downloaded {candidate.name} ({candidate.stat().st_size / (1024 * 1024):.1f} MB)")
                    return candidate, info
        except Exception as e:
            print(f"  Client {client} failed: {e}")
            continue
    
    raise RuntimeError("All YouTube player clients failed to download video")


def get_video_info(video_path: Path) -> dict:
    ffprobe = ffprobe_bin()
    cmd = [
        ffprobe, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration,r_frame_rate",
        "-of", "json", str(video_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    info = json.loads(result.stdout)
    stream = info.get("streams", [{}])[0]
    width = int(stream.get("width", 1080))
    height = int(stream.get("height", 1920))
    duration = float(stream.get("duration", 0))
    fps_str = stream.get("r_frame_rate", "30/1")
    if "/" in fps_str:
        num, den = fps_str.split("/")
        fps = float(num) / float(den)
    else:
        fps = float(fps_str)
    return {"width": width, "height": height, "duration": duration, "fps": fps}


def build_gloccy_filter(preset_name: str, width: int, height: int) -> str:
    preset = GLOCY_PRESETS.get(preset_name, GLOCY_PRESETS["glossy"])
    filter_parts = []
    label_idx = 0
    
    def next_label() -> str:
        nonlocal label_idx
        label = f"[v{label_idx}]"
        label_idx += 1
        return label
    
    cur = "[0:v]"
    
    if preset.get("colorgrade"):
        out = next_label()
        filter_parts.append(f"{cur}{preset['colorgrade']}{out}")
        cur = out
    
    if preset.get("colorbalance"):
        out = next_label()
        filter_parts.append(f"{cur}colorbalance={preset['colorbalance']}{out}")
        cur = out
    
    if preset.get("curves"):
        out = next_label()
        filter_parts.append(f"{cur}curves={preset['curves']}{out}")
        cur = out
    
    if preset.get("eq"):
        out = next_label()
        filter_parts.append(f"{cur}eq={preset['eq']}{out}")
        cur = out
    
    if preset.get("sharpen"):
        out = next_label()
        filter_parts.append(f"{cur}{preset['sharpen']}{out}")
        cur = out
    
    if preset.get("film_grain"):
        out = next_label()
        filter_parts.append(f"{cur}{preset['film_grain']}{out}")
        cur = out
    
    if preset.get("vignette"):
        out = next_label()
        filter_parts.append(f"{cur}vignette={preset['vignette']}{out}")
        cur = out
    
    if preset.get("glow"):
        out = next_label()
        filter_parts.append(f"{cur}split=2[glow_src][glow_orig]")
        filter_parts.append(f"[glow_src]{preset['glow']}[glow_fx]")
        filter_parts.append(f"[glow_orig][glow_fx]blend=all_mode=screen:all_opacity=0.2{out}")
        cur = out
    
    if preset.get("letterbox"):
        out = next_label()
        letterbox_h = int(height * 0.1)
        filter_parts.append(
            f"{cur}pad={width}:{height + letterbox_h * 2}:0:{letterbox_h}:color=black{out}"
        )
        cur = out
    
    out = next_label()
    filter_parts.append(f"{cur}format=yuv420p{out}")
    cur = out
    
    return ";".join(filter_parts), cur


def apply_gloccy_effects(
    input_path: Path,
    output_path: Path,
    preset_name: str = "glossy",
    seconds: float = 0,
    width: int = 1080,
    height: int = 1920,
    keep_audio: bool = False,
    start_time: float = 0,
) -> None:
    ffmpeg = ffmpeg_bin()
    
    if seconds and seconds > 0:
        info = get_video_info(input_path)
        if info["duration"] > seconds:
            seconds = min(seconds, info["duration"])
    
    if preset_name.lower() in ("", "none"):
        cmd = [ffmpeg, "-y"]
        if start_time > 0:
            cmd += ["-ss", str(start_time)]
        cmd += ["-i", str(input_path)]
        if seconds and seconds > 0:
            cmd += ["-t", str(seconds)]
        cmd += [
            "-vf", f"scale={width}:{height},format=yuv420p",
            "-r", "30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        ]
        if keep_audio:
            cmd += ["-map", "0:a?", "-c:a", "aac", "-b:a", "192k"]
        else:
            cmd += ["-an"]
        cmd.append(str(output_path))
        print("Downloading without effect...")
        subprocess.run(cmd, check=True)
        print(f"Created video: {output_path}")
        return
    
    filter_graph, out_label = build_gloccy_filter(preset_name, width, height)
    
    cmd = [ffmpeg, "-y"]
    if start_time > 0:
        cmd += ["-ss", str(start_time)]
    cmd += ["-i", str(input_path)]
    if seconds and seconds > 0:
        cmd += ["-t", str(seconds)]
    
    cmd += [
        "-filter_complex", filter_graph,
        "-map", out_label,
        "-r", "30",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    ]
    
    if keep_audio:
        cmd += ["-map", "0:a?", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    
    cmd.append(str(output_path))
    
    print(f"Applying '{preset_name}' gloccy effect...")
    print(f"Filter graph: {filter_graph[:200]}...")
    subprocess.run(cmd, check=True)
    print(f"Created gloccy video: {output_path}")


def process_single_url(
    url: str,
    output_path: Path,
    preset: str = "glossy",
    seconds: float = 5.0,
    width: int = 1080,
    height: int = 1920,
    keep_audio: bool = False,
    cookies_from_browser: Optional[str] = None,
    cookies_file: Optional[str] = None,
    start_time: float = 0,
) -> tuple[Path, dict]:
    tmp_dir = Path(tempfile.mkdtemp(prefix="dl-gloccy-"))
    try:
        if is_social_media(url):
            raw, metadata = download_youtube(url, tmp_dir, cookies_from_browser, cookies_file)
        else:
            raw = tmp_dir / "source.mp4"
            download_direct(url, raw)
            metadata = {}
        
        apply_gloccy_effects(
            raw, output_path,
            preset_name=preset,
            seconds=seconds,
            width=width,
            height=height,
            keep_audio=keep_audio,
            start_time=start_time,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    
    # Print metadata at the end
    if metadata:
        print("\n" + format_metadata(metadata))
    
    return output_path, metadata


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download reels from Instagram/YouTube and apply glossy/gloccy effects",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Presets available:
{chr(10).join(f"  {k:12} - {v['description']}" for k, v in GLOCY_PRESETS.items())}

Examples:
  python3 scripts/download_and_gloccy.py "https://www.instagram.com/reel/XXXX"
  python3 scripts/download_and_gloccy.py "https://youtube.com/shorts/XXXX" --preset cinematic
  python3 scripts/download_and_gloccy.py "https://instagram.com/reel/XXXX" --out assets/videos/my_reel.mp4
  python3 scripts/download_and_gloccy.py "url1" "url2" "url3" --batch --out-dir assets/videos/gloccy
        """
    )
    
    parser.add_argument("urls", nargs="*", help="Instagram Reel, YouTube Shorts, or direct video URLs")
    parser.add_argument("--out", type=Path, help="Output path for single URL (default: assets/videos/gloccy_<id>.mp4)")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "assets" / "videos" / "gloccy",
                        help="Output directory for batch mode (default: assets/videos/gloccy)")
    parser.add_argument("--preset", choices=["none"] + list(GLOCY_PRESETS.keys()), default="glossy",
                        help="Gloccy effect preset (default: glossy). Use 'none' for no effect.")
    parser.add_argument("--seconds", type=float, default=5.0,
                        help="Trim length in seconds (default 5). Use 0 to keep full clip.")
    parser.add_argument("--width", type=int, default=1080, help="Target width (default 1080)")
    parser.add_argument("--height", type=int, default=1920, help="Target height (default 1920)")
    parser.add_argument("--keep-audio", action="store_true", help="Keep the clip's audio (default: strip it)")
    parser.add_argument("--cookies-from-browser", choices=["chrome", "firefox", "safari", "edge"],
                        help="Extract cookies from browser for YouTube/Instagram auth")
    parser.add_argument("--cookies-file", type=Path, help="Path to cookies.txt file for auth")
    parser.add_argument("--start-time", type=float, default=0, help="Start time in seconds")
    parser.add_argument("--batch", action="store_true", help="Process multiple URLs in batch mode")
    parser.add_argument("--list-presets", action="store_true", help="List available presets and exit")
    
    args = parser.parse_args()
    
    if args.list_presets:
        print("Available Gloccy Presets:")
        for name, preset in GLOCY_PRESETS.items():
            print(f"  {name:12} - {preset['description']}")
        return 0
    
    if not args.urls:
        parser.error("the following arguments are required: urls")
    
    try:
        ffmpeg_bin()
    except RuntimeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    
    if len(args.urls) == 1 and not args.batch:
        if args.out:
            out_path = args.out if args.out.is_absolute() else ROOT / args.out
        else:
            out_dir = ROOT / "assets" / "videos"
            out_dir.mkdir(parents=True, exist_ok=True)
            import hashlib
            url_hash = hashlib.md5(args.urls[0].encode()).hexdigest()[:8]
            out_path = out_dir / f"gloccy_{url_hash}.mp4"
        
        out_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            process_single_url(
                args.urls[0], out_path,
                preset=args.preset,
                seconds=args.seconds,
                width=args.width,
                height=args.height,
                keep_audio=args.keep_audio,
                cookies_from_browser=args.cookies_from_browser,
                cookies_file=str(args.cookies_file) if args.cookies_file else None,
                start_time=args.start_time,
            )
        except (RuntimeError, subprocess.CalledProcessError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        
        print(f"Saved gloccy reel: {out_path}")
        rel = out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path
        print(f"Add to a scene in your plan: \"video\": \"{rel}\"")
        return 0
    
    else:
        out_dir = args.out_dir if args.out_dir.is_absolute() else ROOT / args.out_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        
        import hashlib
        results = []
        for i, url in enumerate(args.urls):
            url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
            out_path = out_dir / f"gloccy_{i+1:03d}_{url_hash}.mp4"
            
            try:
                print(f"\n[{i+1}/{len(args.urls)}] Processing: {url}")
                process_single_url(
                    url, out_path,
                    preset=args.preset,
                    seconds=args.seconds,
                    width=args.width,
                    height=args.height,
                    keep_audio=args.keep_audio,
                    cookies_from_browser=args.cookies_from_browser,
                    cookies_file=str(args.cookies_file) if args.cookies_file else None,
                    start_time=args.start_time,
                )
                results.append((url, out_path, True))
            except (RuntimeError, subprocess.CalledProcessError) as error:
                print(f"  Failed: {error}")
                results.append((url, out_path, False))
        
        print("\n" + "=" * 60)
        print("BATCH PROCESSING COMPLETE")
        print("=" * 60)
        for url, path, success in results:
            status = "OK" if success else "FAILED"
            print(f"  [{status}] {path.name} <- {url[:60]}...")
        
        return 0 if all(r[2] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())