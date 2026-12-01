#!/usr/bin/env python3
"""Use the local Ollama API to generate a Hindi video plan."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


def call_ollama(url: str, model: str, prompt: str) -> dict:
    body = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2},
    }).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=1500) as response:
            result = json.load(response)
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Ollama returned HTTP {error.code}: {details}") from error
    except URLError as error:
        raise RuntimeError(f"Could not reach Ollama: {error.reason}") from error
    try:
        return json.loads(result.get("response", "{}"))
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Ollama did not return valid JSON: {result.get('response', '')}") from error


def strip_citations(text: str) -> str:
    """Remove [S#] tags so they never reach narration or titles."""
    return re.sub(r"\s*\[S\d+\]", "", text or "").replace("(single source)", "").strip()


def clean_text(text: str) -> str:
    """Strip citations and internal markers so text can face a viewer."""
    clean = strip_citations(text).replace("(YouTube metadata)", "").strip()
    return "" if clean.startswith("Unconfirmed") else clean


def devanagari_share(text: str) -> float:
    """Fraction of letters that are Devanagari; guards against English drafts."""
    letters = [ch for ch in text or "" if ch.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for ch in letters if "\u0900" <= ch <= "\u097f") / len(letters)


def ending_question(script: str) -> str:
    """Last interrogative sentence, so the call to action survives the merge."""
    sentences = [s.strip() for s in re.split(r"(?<=[।?!])\s*", script) if s.strip()]
    for sentence in reversed(sentences):
        if "?" in sentence or re.search(r"क्या|कैसे|क्यों|कौन|कब|कहाँ", sentence):
            return sentence if sentence.endswith(("?", "।")) else sentence + "?"
    return sentences[-1] if sentences else ""


def build_scenes(plan: dict, script: str, max_scenes: int = 6) -> list[dict]:
    """Split the narration into scene-sized beats with speaking-time durations."""
    sentences = [s.strip() for s in re.split(r"(?<=[।?!])\s*", script) if len(s.strip()) > 15]
    if not sentences:
        return plan.get("scenes", [])

    # Group sentences until roughly max_scenes beats exist.
    per_scene = max(1, round(len(sentences) / max_scenes))
    groups = [" ".join(sentences[i:i + per_scene])
              for i in range(0, len(sentences), per_scene)]
    groups = groups[:max_scenes]

    words = max(len(script.split()), 1)
    total = round(max(25.0, words / 2.4 + 1.0), 1)   # ~2.4 Hindi words per second
    weights = [len(g) for g in groups]
    durations = [max(4.0, round(total * w / sum(weights), 1)) for w in weights]

    template = (plan.get("scenes") or [{}])[0]
    scenes = []
    for index, (text, duration) in enumerate(zip(groups, durations)):
        display = text if len(text) <= 110 else text[:107].rstrip() + "…"
        scene = {
            "color": template.get("color", "#111827"),
            "duration": duration,
            "text": display,
            "transform": template.get("transform", {"fade_in": 0.5, "fade_out": 0.5}),
            "image_query": template.get("image_query") or plan.get("topic", {}).get("title", ""),
        }
        if index == 0 and template.get("image"):
            scene["image"] = template["image"]
        scenes.append(scene)
    return scenes


def build_from_research(plan: dict, plan_path: Path, brief_path: Path,
                        keep_scenes: bool = False) -> int:
    """Populate the plan from a research brief instead of calling the model."""
    if not brief_path.exists():
        print(f"Research brief not found: {brief_path}", file=sys.stderr)
        print("Run: python3 scripts/research_topic.py plans/selected-topic.json", file=sys.stderr)
        return 1

    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    video = brief.get("video_ready", {}) or {}
    script = strip_citations(video.get("script_hi", ""))
    if len(script) < 200 or devanagari_share(script) < 0.4:
        print("The research brief has no usable Hindi script (video_ready.script_hi).", file=sys.stderr)
        if script:
            print(f"Found {len(script)} characters, only "
                  f"{devanagari_share(script):.0%} Devanagari - likely an English draft "
                  "or a model placeholder.", file=sys.stderr)
        print("Run the model pass or write the script, then retry:", file=sys.stderr)
        print("  python3 scripts/research_topic.py plans/selected-topic.json --model llama3.2:3b",
              file=sys.stderr)
        return 1

    titles = [strip_citations(t) for t in video.get("titles", []) if isinstance(t, str)]
    what = brief.get("what", {}) or {}
    why = brief.get("why", {}) or {}
    details = brief.get("key_details", {}) or {}
    impact = brief.get("impact", {}) or {}
    topic = plan.get("topic", {})

    plan["content_brief"] = {
        "Topic": clean_text(what.get("summary", "")) or topic.get("title", ""),
        "Main points": [clean_text(p) for p in details.get("highlights", [])[:4]],
        "Important facts": [clean_text(p) for p in details.get("confirmed", [])[:4]],
        "Opinion or message": clean_text(why.get("popular_now", "")),
        "Video duration": "45 seconds",
        "Tone": "informative",
        "Ending question": ending_question(script),
    }
    plan["script"] = script
    plan["video_title"] = titles[0] if titles else topic.get("title", "")

    cited = sorted(set(re.findall(r"\[(S\d+)\]", json.dumps(brief))))
    description = [plan["video_title"],
                   clean_text(what.get("summary", "")),
                   clean_text(impact.get("next", ""))]
    if cited:
        description.append("स्रोत: " + ", ".join(cited))
    plan["video_description"] = "\n\n".join(filter(None, description))

    hashtags = re.findall(r"#([A-Za-z0-9_]+)", topic.get("description", ""))
    if not hashtags:
        hashtags = re.findall(r"[A-Za-z0-9]{3,}", topic.get("title", ""))[:4]
    plan["hashtags"] = [f"#{tag}" for tag in dict.fromkeys(hashtags)][:8] or ["#Trending"]
    plan["title_ideas"] = titles
    plan["thumbnail_idea"] = strip_citations(video.get("thumbnail_idea", ""))
    plan["research_brief"] = str(brief_path.relative_to(ROOT)) if brief_path.is_relative_to(ROOT) \
        else str(brief_path)

    if not keep_scenes:
        plan["scenes"] = build_scenes(plan, script)
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    description_path = ROOT / "output" / "selected-topic-description.txt"
    description_path.write_text(
        f"{plan['video_title']}\n\n{plan['video_description']}\n\n"
        + " ".join(plan["hashtags"]),
        encoding="utf-8",
    )

    print(f"Plan updated from {brief_path.name}")
    print(f"Title: {plan['video_title']}")
    print(f"Script: {len(script.split())} words")
    print(f"Hashtags: {' '.join(plan['hashtags'])}")
    print(f"Scenes: {len(plan.get('scenes', []))} "
          f"({sum(float(s['duration']) for s in plan.get('scenes', [])):.0f}s total)")
    print("\nNext:")
    display = plan_path.relative_to(ROOT) if plan_path.is_relative_to(ROOT) else plan_path
    print(f"python3 scripts/fetch_scene_images.py {display} --count 1 --apply")
    print(f"python3 scripts/render_video.py {display}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a Hindi plan with local Ollama")
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument("--url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--plan", type=Path, default=ROOT / "plans/selected-topic.json")
    parser.add_argument("--from-research", action="store_true",
                        help="Build the plan from plans/research-brief.json instead of Ollama")
    parser.add_argument("--brief", type=Path, default=ROOT / "plans/research-brief.json")
    parser.add_argument("--keep-scenes", action="store_true",
                        help="With --from-research: keep the existing scenes instead of rebuilding them")
    args = parser.parse_args()

    plan_path = args.plan if args.plan.is_absolute() else ROOT / args.plan
    if not plan_path.exists():
        print(f"Plan not found: {plan_path}", file=sys.stderr)
        return 1
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    if args.from_research:
        brief_path = args.brief if args.brief.is_absolute() else ROOT / args.brief
        return build_from_research(plan, plan_path, brief_path, args.keep_scenes)

    topic = plan.get("topic", {})
    title = topic.get("title", "")
    description = topic.get("description", "")[:6000]
    prompt = f"""You are a careful Hindi YouTube research and script assistant.

Create an original 35-45 second Hindi commentary video plan for this selected
YouTube topic. Return ONLY valid JSON with exactly these keys:

Topic, Main points, Important facts, Opinion or message, Video duration, Tone,
Ending question, video_title, video_description, hashtags, script

Selected title: {title}
Source metadata and description:
{description}

Rules:
- Write every value in natural Hindi, except proper names and the original title.
- Use only facts explicitly present in the source metadata above.
- If a fact is not present, write "उपलब्ध जानकारी में नहीं बताया गया" instead of guessing.
- Do not treat a song title as a ritual, event, or story unless the source says so.
- Do not copy lyrics, trailer wording, or another creator's script.
- The script must be original Hindi narration matching the brief.
- The script must end with the Ending question.
- video_title must be a short Hindi/English mixed title suitable for YouTube.
- video_description must be an original 2-4 paragraph Hindi description with a
  clear summary, viewer value, and a call to action. Do not copy the source
  description or include unsupported claims.
- hashtags must be a list of 5-8 relevant hashtags.
"""

    try:
        brief = call_ollama(args.url, args.model, prompt)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    plan["content_brief"] = {key: brief.get(key, "") for key in (
        "Topic", "Main points", "Important facts", "Opinion or message",
        "Video duration", "Tone", "Ending question",
    )}
    plan["video_title"] = brief.get("video_title", topic.get("title", ""))
    plan["video_description"] = brief.get("video_description", "")
    plan["hashtags"] = brief.get("hashtags", [])
    plan["script"] = brief.get("script", "")
    description_path = ROOT / "output" / "selected-topic-description.txt"
    description_path.write_text(
        f"{plan['video_title']}\n\n{plan['video_description']}\n\n"
        + " ".join(plan["hashtags"] if isinstance(plan["hashtags"], list) else [str(plan["hashtags"])]),
        encoding="utf-8",
    )
    plan["scenes"][0]["duration"] = 45
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved AI-generated Hindi plan to {plan_path}")
    print(json.dumps(plan["content_brief"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
