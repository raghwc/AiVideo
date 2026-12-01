#!/usr/bin/env python3
"""Test the local Ollama API with the project's Hindi video brief format."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


def make_prompt(topic: dict) -> str:
    return f"""You are a YouTube trend research assistant.

Create an original Hindi video brief using exactly this format:

Topic:
Main points:
Important facts:
Opinion or message:
Video duration:
Tone:
Ending question:

Topic: {topic.get('title', '')}

Available context:
{topic.get('description', '')[:5000]}

Create a 45-second Hindi commentary idea. Do not copy song lyrics, trailer
text, or another creator's script. Clearly separate confirmed facts from
interpretation.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Test local Ollama generation")
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument("--url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--topic", type=int, default=4, help="Rank from plans/youtube-trends.json")
    parser.add_argument("--trends", type=Path, default=ROOT / "plans/youtube-trends.json")
    args = parser.parse_args()

    trends_path = args.trends if args.trends.is_absolute() else ROOT / args.trends
    if not trends_path.exists():
        print(f"Trend file not found: {trends_path}", file=sys.stderr)
        return 1
    trends = json.loads(trends_path.read_text(encoding="utf-8"))
    topic = next((item for item in trends.get("videos", []) if item.get("rank") == args.topic), None)
    if not topic:
        print(f"Topic rank {args.topic} was not found.", file=sys.stderr)
        return 1

    body = json.dumps({
        "model": args.model,
        "prompt": make_prompt(topic),
        "stream": False,
    }).encode("utf-8")
    request = Request(args.url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=120) as response:
            result = json.load(response)
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        print(f"Ollama returned HTTP {error.code}: {details}", file=sys.stderr)
        return 1
    except URLError as error:
        print(f"Could not reach Ollama at {args.url}: {error.reason}", file=sys.stderr)
        return 1

    print(result.get("response", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
