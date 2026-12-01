#!/usr/bin/env python3
"""
Research a topic using Ollama and generate structured content for video production.

Usage:
    python research_topic.py --topic "GTA6"
    python research_topic.py --topic "AI regulation" --model llama3.2:3b
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

import requests


DEFAULT_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://127.0.0.1:11434"


PROMPT_TEMPLATE = '''You are a professional researcher. Research: "{topic}" (as of 2026).

Return ONLY valid JSON:

{{
  "topic": "{topic}",
  "research_date": "2026-11-21",
  "overview": {{"what_is_it": "...", "why_it_matters": "..."}},
  "timeline": [{{"date": "YYYY-MM-DD", "event": "...", "significance": "..."}}],
  "facts_vs_rumors": {{"confirmed_facts": [...], "rumors_speculation": [...]}},
  "video_script": {{"duration_minutes": 5, "hook": "...", "sections": [{{"title": "...", "duration_seconds": 60, "content": "..."}}], "cta": "...", "estimated_word_count": 750}},
  "title_ideas": ["Title 1", "Title 2", "Title 3", "Title 4", "Title 5"],
  "sources": [{{"title": "...", "url": "https://...", "type": "news|official|wiki", "date": "YYYY-MM-DD", "key_points": [...]}}
]}

Include: 8+ timeline events, 5+ facts, 3+ rumors, 4 script sections, 8+ sources. Be specific with dates/names.'''


def call_ollama(prompt: str, model: str, timeout: int = 300) -> dict:
    """Call Ollama API and return parsed JSON response."""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.3,
            "num_predict": 2000,
            "num_ctx": 4096,
        }
    }
    
    print(f"Calling Ollama ({model})...", file=sys.stderr)
    start = time.time()
    
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json=payload,
        timeout=timeout
    )
    resp.raise_for_status()
    
    elapsed = time.time() - start
    print(f"Ollama responded in {elapsed:.1f}s", file=sys.stderr)
    
    result = resp.json()
    response_text = result.get("response", "")
    
    try:
        return json.loads(response_text)
    except json.JSONDecodeError as e:
        print(f"Failed to parse JSON: {e}", file=sys.stderr)
        print(f"Raw response: {response_text[:500]}...", file=sys.stderr)
        raise


def save_output(data: dict, topic: str, output_dir: Path) -> Path:
    """Save research output to JSON file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_topic = "".join(c if c.isalnum() else "_" for c in topic)
    output_file = output_dir / f"{safe_topic}_research.json"
    output_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return output_file


def print_summary(data: dict):
    """Print a human-readable summary."""
    print("\n" + "=" * 60)
    print(f"RESEARCH REPORT: {data['topic']}")
    print("=" * 60)
    
    print(f"\n📋 OVERVIEW")
    print(f"  What: {data['overview']['what_is_it'][:200]}...")
    print(f"  Why: {data['overview']['why_it_matters'][:200]}...")
    
    print(f"\n📅 TIMELINE ({len(data['timeline'])} events)")
    for event in data['timeline'][:3]:
        print(f"  {event['date']}: {event['event'][:80]}...")
    if len(data['timeline']) > 3:
        print(f"  ... and {len(data['timeline']) - 3} more events")
    
    print(f"\n✅ CONFIRMED FACTS ({len(data['facts_vs_rumors']['confirmed_facts'])})")
    for fact in data['facts_vs_rumors']['confirmed_facts'][:3]:
        print(f"  • {fact[:100]}...")
    
    print(f"\n🤔 RUMORS/SPECULATION ({len(data['facts_vs_rumors']['rumors_speculation'])})")
    for rumor in data['facts_vs_rumors']['rumors_speculation'][:3]:
        print(f"  • {rumor[:100]}...")
    
    print(f"\n🎬 VIDEO SCRIPT ({data['video_script']['estimated_word_count']} words, {data['video_script']['duration_minutes']} min)")
    print(f"  Hook: {data['video_script']['hook'][:80]}...")
    for section in data['video_script']['sections']:
        print(f"  • {section['title']} ({section['duration_seconds']}s)")
    print(f"  CTA: {data['video_script']['cta'][:80]}...")
    
    print(f"\n📝 TITLE IDEAS")
    for i, title in enumerate(data['title_ideas'], 1):
        print(f"  {i}. {title}")
    
    print(f"\n📚 SOURCES ({len(data['sources'])})")
    for src in data['sources'][:5]:
        print(f"  • [{src['type']}] {src['title']} ({src['date']})")
    if len(data['sources']) > 5:
        print(f"  ... and {len(data['sources']) - 5} more sources")


def main():
    parser = argparse.ArgumentParser(
        description="Research a topic using Ollama and generate video content",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python research_topic.py --topic "GTA6"
  python research_topic.py --topic "AI regulation 2024" --model llama3.1:8b
  python research_topic.py --topic "Bitcoin ETF" --output-dir ./research
        """
    )
    parser.add_argument("--topic", required=True, help="Topic to research (e.g., 'GTA6')")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Ollama model (default: {DEFAULT_MODEL})")
    parser.add_argument("--output-dir", type=Path, default=Path("research_output"), help="Output directory")
    parser.add_argument("--timeout", type=int, default=300, help="Request timeout in seconds")
    parser.add_argument("--no-save", action="store_true", help="Don't save JSON file")
    parser.add_argument("--raw", action="store_true", help="Output raw JSON to stdout")
    
    args = parser.parse_args()
    
    # Check Ollama is running
    try:
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
    except requests.RequestException:
        print("Error: Ollama not running. Start with: ollama serve", file=sys.stderr)
        return 1
    
    # Check model exists
    try:
        tags = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5).json()
        models = [m["name"] for m in tags.get("models", [])]
        if args.model not in models:
            print(f"Warning: Model '{args.model}' not found. Available: {', '.join(models[:5])}", file=sys.stderr)
    except:
        pass
    
    # Generate prompt
    prompt = PROMPT_TEMPLATE.replace("{topic}", args.topic)
    
    # Call Ollama
    try:
        result = call_ollama(prompt, args.model, args.timeout)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    
    # Output
    if args.raw:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print_summary(result)
    
    # Save
    if not args.no_save:
        output_file = save_output(result, args.topic, args.output_dir)
        print(f"\n💾 Saved to: {output_file}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())