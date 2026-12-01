#!/usr/bin/env python3
"""Fetch YouTube popular-video metadata and save it as a video-planning feed."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

try:
    import certifi
except ImportError:  # pragma: no cover - handled by the setup command
    certifi = None


ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://www.googleapis.com/youtube/v3/videos"


def load_local_env() -> None:
    """Load simple KEY=VALUE entries from the project-local .env file."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip().strip('"').strip("'")
        if name and value and name not in os.environ:
            os.environ[name] = value


def fetch_trends(api_key: str, region: str, category: str | None, limit: int) -> dict:
    params = {
        "part": "snippet,statistics,contentDetails",
        "chart": "mostPopular",
        "regionCode": region.upper(),
        "maxResults": str(limit),
        "key": api_key,
    }
    if category:
        params["videoCategoryId"] = category

    request_url = f"{API_URL}?{urlencode(params)}"
    try:
        ssl_context = (
            ssl.create_default_context(cafile=certifi.where())
            if certifi
            else ssl.create_default_context()
        )
        with urlopen(request_url, timeout=30, context=ssl_context) as response:
            return json.load(response)
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"YouTube API returned HTTP {error.code}: {details}") from error
    except URLError as error:
        raise RuntimeError(f"Could not reach YouTube API: {error.reason}") from error


def normalise(payload: dict, region: str, category: str | None) -> dict:
    videos = []
    for rank, item in enumerate(payload.get("items", []), start=1):
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        video_id = item.get("id", "")
        videos.append({
            "rank": rank,
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "title": snippet.get("title", ""),
            "description": snippet.get("description", ""),
            "channel": snippet.get("channelTitle", ""),
            "channel_id": snippet.get("channelId", ""),
            "published_at": snippet.get("publishedAt", ""),
            "category_id": snippet.get("categoryId", ""),
            "thumbnail": snippet.get("thumbnails", {}).get("high", {}).get("url", ""),
            "views": int(stats.get("viewCount", 0)),
            "likes": int(stats.get("likeCount", 0)),
            "comments": int(stats.get("commentCount", 0)),
            "duration": item.get("contentDetails", {}).get("duration", ""),
        })

    return {
        "source": "YouTube Data API v3",
        "chart": "mostPopular",
        "region": region.upper(),
        "category_id": category or "all",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "videos": videos,
    }


def main() -> int:
    load_local_env()
    parser = argparse.ArgumentParser(description="Fetch YouTube popular-video data")
    parser.add_argument("--region", default="IN", help="Two-letter region code, default: IN")
    parser.add_argument("--category", help="Optional YouTube video category ID")
    parser.add_argument("--limit", type=int, default=25, choices=range(1, 51), metavar="1-50")
    parser.add_argument("--output", type=Path, default=ROOT / "plans/youtube-trends.json")
    args = parser.parse_args()

    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        print("Error: set YOUTUBE_API_KEY before running this command.", file=sys.stderr)
        return 1

    try:
        payload = fetch_trends(api_key, args.region, args.category, args.limit)
        result = normalise(payload, args.region, args.category)
        output = args.output if args.output.is_absolute() else ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Saved {len(result['videos'])} videos to {output}")
    for video in result["videos"][:5]:
        print(f"{video['rank']:>2}. {video['title']} ({video['views']:,} views)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
