#!/usr/bin/env python3
"""Select a fetched trend and create a multilingual video-plan starter."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VOICE_BY_LANGUAGE = {
    "en": "en-IN-PrabhatNeural",
    "hi": "hi-IN-MadhurNeural",
}
FONT_BY_LANGUAGE = {
    "en": "/System/Library/Fonts/Geneva.ttf",
    "hi": "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
}
RESEARCH_PROMPT_TEMPLATE = """Research this topic thoroughly using the latest information available as of {today}. Search multiple sources, and cross-check facts before including them.

Cover these sections:

1. WHAT
- What is {topic}? Explain in simple words for beginners.
- Who is behind it (creator, company, team)?
- Current status as of today.

2. WHY
- Why is it popular or talked about right now?
- Why do people care about it?
- Why was it delayed, changed, or controversial (if relevant)?

3. TIMELINE
- Key events and milestones with exact dates.

4. KEY DETAILS
- Main features, facts, and highlights.
- How it differs from the previous version or competitors.
- Confirmed facts vs. rumors or leaks (label each clearly).

5. IMPACT AND WHAT'S NEXT
- Who it affects and how.
- What could happen next.

6. VIDEO-READY OUTPUT
- 5 surprising facts most people don't know.
- A 5-minute video script with a strong hook, main points, and conclusion.
- 5 catchy title ideas and 1 thumbnail idea.

Rules:
- Use only the most recent information and mention the date of each source.
- List the sources (with links) for every major fact.
- If something is unconfirmed, say so. Do not guess.
- Keep the language simple and engaging."""


def starter_script(video: dict, language: str) -> str:
    title = video.get("title", "")
    if language == "hi":
        return (
            f"आज का ट्रेंडिंग विषय है: {title}. "
            "इस वीडियो में हम इस विषय का संक्षिप्त संदर्भ और दर्शकों की प्रतिक्रिया समझेंगे। "
            "यह एक शुरुआती विश्लेषण है; आधिकारिक जानकारी और अटकलों को अलग-अलग समझना जरूरी है। "
            "आपकी राय क्या है? कमेंट में बताइए।"
        )
    return (
        f"Today’s trending topic is: {title}. "
        "In this video, we will explain the context and audience reaction. "
        "This is an original short analysis; confirmed facts and speculation should be kept separate. "
        "What do you think? Comment below."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Select a YouTube trend for a video plan")
    parser.add_argument("--input", type=Path, default=ROOT / "plans/youtube-trends.json")
    parser.add_argument("--language", choices=("en", "hi"), default="hi")
    parser.add_argument("--topic", type=int, help="Rank number to select; otherwise prompt interactively")
    parser.add_argument("--output", type=Path, default=ROOT / "plans/selected-topic.json")
    parser.add_argument("--research", action="store_true",
                        help="Collect live sources and draft the research brief after selecting")
    parser.add_argument("--model", default="llama3.2:3b", help="Ollama model for the research brief")
    parser.add_argument("--script-words", type=int, default=550,
                        help="Target word count for the Hindi video script")
    parser.add_argument("--sources-only", action="store_true",
                        help="With --research: collect sources but skip the model call")
    args = parser.parse_args()

    source = args.input if args.input.is_absolute() else ROOT / args.input
    if not source.exists():
        print(f"Error: trend file does not exist: {source}", file=sys.stderr)
        print("Run scripts/youtube_trends.py first.", file=sys.stderr)
        return 1

    data = json.loads(source.read_text(encoding="utf-8"))
    videos = data.get("videos", [])
    if not videos:
        print("Error: no videos found in the trend file.", file=sys.stderr)
        return 1

    print("\nAvailable topics:\n")
    for video in videos:
        print(f"{video['rank']:>2}. {video['title']} ({video['views']:,} views)")

    selected_rank = args.topic
    if selected_rank is None:
        try:
            selected_rank = int(input("\nSelect a topic number: "))
        except ValueError:
            print("Error: enter a numeric topic number.", file=sys.stderr)
            return 1

    selected = next((video for video in videos if video["rank"] == selected_rank), None)
    if selected is None:
        print(f"Error: topic {selected_rank} was not found.", file=sys.stderr)
        return 1

    language_name = "Hindi" if args.language == "hi" else "English"
    script = starter_script(selected, args.language)
    today = date.today().isoformat()
    result = {
        "width": 1280,
        "height": 720,
        "fps": 30,
        "topic": selected,
        "language": args.language,
        "language_name": language_name,
        "voice": VOICE_BY_LANGUAGE[args.language],
        "font_file": FONT_BY_LANGUAGE[args.language],
        "research_prompt": RESEARCH_PROMPT_TEMPLATE.format(
            today=today, topic=selected["title"]),
        "content_brief": {
            "Topic": selected["title"],
            "Main points": [],
            "Important facts": [
                f"Published by: {selected.get('channel', '')}",
                f"Published at: {selected.get('published_at', '')}",
                f"Views at fetch time: {selected.get('views', 0):,}",
            ],
            "Opinion or message": "",
            "Video duration": "35 seconds",
            "Tone": "informative",
            "Ending question": "",
        },
        "script": script,
        "scenes": [
            {
                "color": "#111827",
                "duration": 30,
                "text": selected["title"],
                "transform": {"fade_in": 0.5, "fade_out": 0.5}
            }
        ],
        "photos_directory": "assets/backgrounds/selected-topic",
        "output": "output/selected-topic.mp4",
    }
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSelected: {selected['title']}")
    print(f"Saved: {output}")
    print(f"Language: {language_name}")
    print("\nContent format saved in selected-topic.json:")
    for key, value in result["content_brief"].items():
        print(f"{key}: {value}")
    print("\nResearch prompt saved in selected-topic.json under 'research_prompt'.")
    if args.research:
        print("\nResearching this topic from live sources...")
        sys.path.insert(0, str(ROOT / "scripts"))
        from research_topic import run_research  # noqa: PLC0415 - optional heavy step

        try:
            run_research(output, args.model, args.script_words, sources_only=args.sources_only)
        except (RuntimeError, OSError, ValueError) as error:
            print(f"Research failed: {error}", file=sys.stderr)
            print("The plan is saved; rerun with: "
                  f"python3 scripts/research_topic.py {output.relative_to(ROOT)}", file=sys.stderr)
            return 1
        print("\nNext steps:")
        print(f"python3 scripts/generate_local_plan.py --model {args.model}")
        print(f"python3 scripts/fetch_scene_images.py {output.relative_to(ROOT)} --count 1 --apply")
        print(f"python3 scripts/render_video.py {output.relative_to(ROOT)}")
        return 0

    print("\nCopy and run these commands:")
    print(f"python3 scripts/select_topic.py --topic {selected['rank']} "
          f"--language {args.language} --research")
    print(f"python3 scripts/research_topic.py {output.relative_to(ROOT)} --model {args.model}")
    print(f"python3 scripts/render_video.py {output.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
