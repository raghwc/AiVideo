#!/usr/bin/env python3
"""Generate neural speech using the edge-tts Python library."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path


async def generate(text: str, output: Path, voice: str, rate: str) -> None:
    try:
        import edge_tts
    except ImportError as error:
        raise RuntimeError("Install edge-tts first: python3 -m pip install edge-tts") from error
    output.parent.mkdir(parents=True, exist_ok=True)
    await edge_tts.Communicate(text, voice=voice, rate=rate).save(str(output))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate neural voice audio")
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--voice", default="en-IN-PrabhatNeural")
    parser.add_argument("--rate", default="+0%")
    args = parser.parse_args()
    asyncio.run(generate(args.text, args.output, args.voice, args.rate))
    print(f"Created voice: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
