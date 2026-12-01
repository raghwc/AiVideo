#!/usr/bin/env python3
"""Download a video and prep it as a reels background.

Accepts a direct file URL (.mp4/.mov/.webm) OR a social media URL via yt-dlp
(YouTube, Instagram Reels, TikTok, etc.).
Trims to N seconds, crops/scales to a vertical reel size (default 1080x1920),
and strips audio by default, so it drops straight into a plan's
``scene["video"]``.

Usage:
  python3 scripts/download_video.py <url> [--out PATH] [--seconds 5]
                                  [--width 1080 --height 1920] [--keep-audio]

Examples:
  python3 scripts/download_video.py https://example.com/clip.mp4 --seconds 5
  python3 scripts/download_video.py "https://www.youtube.com/watch?v=XXXX" \
      --out assets/videos/yt1.mp4 --seconds 5
  python3 scripts/download_video.py "https://www.instagram.com/reel/XXXX" \
      --out assets/videos/ig1.mp4 --seconds 5
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}
YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "m.youtube.com", "music.youtube.com")


INSTAGRAM_HOSTS = ("instagram.com", "www.instagram.com")
TIKTOK_HOSTS = ("tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com")
SOCIAL_HOSTS = YOUTUBE_HOSTS + INSTAGRAM_HOSTS + TIKTOK_HOSTS


def is_youtube(url: str) -> bool:
    return any(host in url for host in YOUTUBE_HOSTS)


def is_social_media(url: str) -> bool:
    """Check if URL is from a platform supported by yt-dlp (YouTube, Instagram, TikTok, etc.)"""
    return any(host in url for host in SOCIAL_HOSTS)


def ffmpeg_bin() -> str:
    local = ROOT / "bin" / "ffmpeg"
    if local.exists():
        return str(local)
    found = shutil.which("ffmpeg")
    if not found:
        raise RuntimeError("'ffmpeg' not found. Install it or provide bin/ffmpeg.")
    return found


def download_direct(url: str, dest: Path) -> None:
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


def download_youtube(url: str, out_dir: Path, start_time: float = 0, end_time: float = None,
                     cookies_from_browser: str = None, cookies_file: str = None) -> Path:
    """Download a YouTube video with yt-dlp into out_dir; return the file.
    
    Args:
        url: YouTube/Instagram/TikTok URL
        out_dir: Output directory
        start_time: Start time in seconds (default 0)
        end_time: End time in seconds (default None = full video)
        cookies_from_browser: Browser name to extract cookies from (chrome, firefox, safari, edge)
        cookies_file: Path to cookies.txt file
    """
    try:
        import yt_dlp
    except ImportError as error:
        raise RuntimeError(
            "yt-dlp is required for social media URLs. Install with: pip install yt-dlp"
        ) from error

    ffmpeg_dir = str((ROOT / "bin").resolve()) if (ROOT / "bin" / "ffmpeg").exists() else None
    
    # Try multiple player clients to work around YouTube SABR experiment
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

        # Add cookie support for YouTube bot detection
        if cookies_from_browser:
            opts["cookies_from_browser"] = (cookies_from_browser,)
        elif cookies_file:
            opts["cookiefile"] = cookies_file

        # Add section downloading if time range specified
        if start_time > 0 or end_time is not None:
            if end_time is not None:
                section = f"*{start_time}-{end_time}"
            else:
                section = f"*{start_time}-"
            opts["download_sections"] = section
            opts["force_keyframes_at_cuts"] = True

        print(f"Downloading social media video (client={client}): {url}" + (f" [{start_time}s-{end_time}s]" if start_time > 0 or end_time else ""))
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            
            for ext in ("mp4", "mkv", "webm", "mov"):
                candidate = out_dir / f"src.{ext}"
                if candidate.exists():
                    print(f"Downloaded {candidate.name} ({candidate.stat().st_size / (1024 * 1024):.1f} MB)")
                    return candidate
        except Exception as e:
            print(f"  Client {client} failed: {e}")
            continue
    
    raise RuntimeError("All YouTube player clients failed to download video")


def prep_clip(raw: Path, out_path: Path, seconds: float, width: int, height: int,
              keep_audio: bool = False, start_time: float = 0) -> None:
    """Crop-to-fill, trim, and encode a clip for use as a reels background."""
    ffmpeg = ffmpeg_bin()
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1"
    )
    cmd = [ffmpeg, "-y", "-i", str(raw)]
    if start_time > 0:
        cmd += ["-ss", str(start_time)]
    if seconds and seconds > 0:
        cmd += ["-t", str(seconds)]
    cmd += ["-vf", vf, "-r", "30"]
    cmd += (["-c:a", "aac", "-b:a", "192k"] if keep_audio else ["-an"])
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]
    print("Processing with ffmpeg...")
    subprocess.run(cmd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Download and prep a reels background video")
    parser.add_argument("url", help="Direct .mp4/.mov/.webm URL, or a YouTube URL")
    parser.add_argument("--out", type=Path,
                        help="Output path (default: assets/videos/clip-bg.mp4)")
    parser.add_argument("--seconds", type=float, default=5.0,
                        help="Trim length in seconds (default 5). Use 0 to keep full clip.")
    parser.add_argument("--width", type=int, default=1080, help="Target width (default 1080)")
    parser.add_argument("--height", type=int, default=1920, help="Target height (default 1920)")
    parser.add_argument("--keep-audio", action="store_true",
                        help="Keep the clip's audio (default: strip it)")
    parser.add_argument("--cookies-from-browser", choices=["chrome", "firefox", "safari", "edge"],
                        help="Extract cookies from browser for YouTube auth")
    parser.add_argument("--cookies-file", type=Path,
                        help="Path to cookies.txt file for YouTube auth")
    args = parser.parse_args()

    try:
        ffmpeg_bin()
    except RuntimeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if args.out:
        out_path = args.out if args.out.is_absolute() else ROOT / args.out
    else:
        out_dir = ROOT / "assets" / "videos"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "clip-bg.mp4"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tmp_dir = Path(tempfile.mkdtemp(prefix="dl-video-"))
    try:
        try:
            if is_social_media(args.url):
                raw = download_youtube(
                    args.url, tmp_dir,
                    cookies_from_browser=args.cookies_from_browser,
                    cookies_file=str(args.cookies_file) if args.cookies_file else None
                )
            else:
                raw = tmp_dir / "source.mp4"
                download_direct(args.url, raw)
            prep_clip(raw, out_path, args.seconds, args.width, args.height, args.keep_audio)
        except (RuntimeError, subprocess.CalledProcessError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    print(f"Saved reels background: {out_path}")
    rel = out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path
    print(f"Add to a scene in your plan: \"video\": \"{rel}\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())