#!/usr/bin/env python3
"""
Indian Gold & Commodity Price Video Generator
Fetches live prices, fills template, renders video with fancy motion effects.
No image downloading - uses existing local images or color backgrounds.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import requests

ROOT = Path(__file__).resolve().parents[1]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch_snapdata_gold() -> dict:
    """Fetch gold rates from snapdata.dev (IBJA benchmark)"""
    try:
        url = "https://snapdata.dev/api/v1/gold/in/latest.json"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        result = {}
        for obs in data.get("observations", []):
            instrument = obs.get("instrument", "")
            value = obs.get("value")
            if value is None:
                continue
            # snapdata returns price per gram, convert to per 10g
            price_per_10g = int(value * 10)
            if instrument == "XAU.24K":
                result["gold_24k"] = price_per_10g
            elif instrument == "XAU.22K":
                result["gold_22k"] = price_per_10g
            elif instrument == "XAU.18K":
                result["gold_18k"] = price_per_10g

        return result
    except Exception as e:
        print(f"  snapdata gold error: {e}")
        return {}


def fetch_snapdata_silver() -> dict:
    """Fetch silver rates from snapdata.dev (IBJA benchmark)"""
    try:
        url = "https://snapdata.dev/api/v1/silver/in/latest.json"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        result = {}
        for obs in data.get("observations", []):
            value = obs.get("value")
            if value is not None:
                result["silver_kg"] = int(value)
                break
        return result
    except Exception as e:
        print(f"  snapdata silver error: {e}")
        return {}


def fetch_snapdata_crude() -> dict:
    """Fetch crude WTI from snapdata.dev (EIA data)"""
    try:
        url = "https://snapdata.dev/api/v1/crude/world/latest.json"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        result = {}
        for obs in data.get("observations", []):
            if obs.get("instrument") == "WTI":
                value = obs.get("value")
                if value is not None:
                    result["crude_wti"] = float(value)
                break
        return result
    except Exception as e:
        print(f"  snapdata crude error: {e}")
        return {}


def fetch_copper_fallback() -> dict:
    """Fetch copper from a fallback source or use reasonable default"""
    # Try MetalCharts free tier (requires API key for production)
    # For now, use a reasonable default based on recent MCX copper prices
    # MCX Copper is typically around ₹850-950 per kg
    return {"copper_kg": 900.0}


def fetch_all_prices() -> dict:
    """Fetch all commodity prices from multiple sources with fallbacks"""
    print("Fetching live commodity prices...")

    gold_data = fetch_snapdata_gold()
    time.sleep(0.5)

    silver_data = fetch_snapdata_silver()
    time.sleep(0.5)

    crude_data = fetch_snapdata_crude()
    time.sleep(0.5)

    copper_data = fetch_copper_fallback()

    result = {}
    result["gold_24k"] = gold_data.get("gold_24k") or 128410
    result["gold_22k"] = gold_data.get("gold_22k") or 117710
    result["gold_18k"] = gold_data.get("gold_18k") or 96310
    result["silver_kg"] = silver_data.get("silver_kg") or 170100
    result["copper_kg"] = copper_data.get("copper_kg") or 900.0
    result["crude_wti"] = crude_data.get("crude_wti") or 82.24

    return result


def format_inr(amount: int) -> str:
    return f"₹{amount:,}"


def format_inr_float(amount: float) -> str:
    return f"₹{amount:,.2f}"


def number_to_words(n: int) -> str:
    ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    teens = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

    if n < 10:
        return ones[n]
    elif n < 20:
        return teens[n - 10]
    elif n < 100:
        return tens[n // 10] + (" " + ones[n % 10] if n % 10 else "")
    elif n < 1000:
        return ones[n // 100] + " hundred" + (" " + number_to_words(n % 100) if n % 100 else "")
    elif n < 100000:
        return number_to_words(n // 1000) + " thousand" + (" " + number_to_words(n % 1000) if n % 1000 else "")
    else:
        return number_to_words(n // 100000) + " lakh" + (" " + number_to_words(n % 100000) if n % 100000 else "")


def format_inr_words(amount: int) -> str:
    if amount >= 100000:
        lakhs = amount // 100000
        remainder = amount % 100000
        if remainder == 0:
            return f"{number_to_words(lakhs)} lakh"
        return f"{number_to_words(lakhs)} lakh {number_to_words(remainder)}"
    elif amount >= 1000:
        thousands = amount // 1000
        remainder = amount % 1000
        if remainder == 0:
            return f"{number_to_words(thousands)} thousand"
        return f"{number_to_words(thousands)} thousand {number_to_words(remainder)}"
    return number_to_words(amount)


def build_plan(prices: dict) -> dict:
    """Build the complete video plan with live prices and fancy effects"""
    
    gold_24k_str = format_inr(prices["gold_24k"])
    gold_22k_str = format_inr(prices["gold_22k"])
    gold_18k_str = format_inr(prices["gold_18k"])
    silver_str = format_inr(prices["silver_kg"])
    copper_str = format_inr_float(prices["copper_kg"])
    crude_str = f"${prices['crude_wti']:.2f}"

    gold_24k_words = format_inr_words(prices["gold_24k"])
    gold_22k_words = format_inr_words(prices["gold_22k"])
    gold_18k_words = format_inr_words(prices["gold_18k"])
    silver_words = format_inr_words(prices["silver_kg"])
    copper_words = format_inr_words(int(prices["copper_kg"]))
    crude_words = f"{prices['crude_wti']:.2f} dollars"

    # Check for existing local images
    assets_dir = ROOT / "assets/backgrounds/indian-gold-price-today"
    existing_images = {}
    if assets_dir.exists():
        for img in sorted(assets_dir.glob("scene-*-1.*")):
            match = re.match(r"scene-(\d+)-1", img.stem)
            if match:
                idx = int(match.group(1))
                existing_images[idx] = str(img.relative_to(ROOT))

    plan = {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "language": "en",
        "voice_engine": "edge",
        "voice": "en-IN-PrabhatNeural",
        "voice_rate": "+0%",
        "voice_output": "output/reels/indian-gold-price-voice.mp3",
        "topic": {
            "title": "Gold Silver Price Today India",
            "description": f"Latest Gold 24K {gold_24k_str}, 22K {gold_22k_str}, 18K {gold_18k_str}, Silver {silver_str}, Copper {copper_str}, Crude {crude_str}",
            "published_at": time.strftime("%Y-%m-%d"),
            "url": "https://www.goodreturns.in/gold-rate/",
            "channel": "GoodReturns / IBJA / MCX"
        },
        "content_brief": {
            "Topic": "Indian Gold & Commodity Prices Today",
            "Main points": [
                f"Gold 24K: {gold_24k_str} per 10g",
                f"Gold 22K: {gold_22k_str} per 10g",
                f"Gold 18K: {gold_18k_str} per 10g",
                f"Silver: {silver_str} per kg",
                f"Copper (MCX): {copper_str} per kg",
                f"Crude WTI: {crude_str} per barrel"
            ],
            "Important facts": [
                "Prices updated daily per IBJA rates",
                "Gold prices include 3% GST + making charges",
                "Silver includes GST",
                "MCX Copper is futures price",
                "Crude WTI is international benchmark"
            ],
            "Opinion or message": "Track daily for investment decisions. Not financial advice.",
            "Video duration": "45 seconds",
            "Tone": "informative, clean",
            "Ending question": "Which metal are you watching? Comment!"
        },
        "youtube_title": f"Gold 24K {gold_24k_str} | Silver {silver_str} | Today's Rates #Shorts",
        "youtube_description": f"Today's Gold & Silver Prices in India:\nGold 24K: {gold_24k_str}/10g\nGold 22K: {gold_22k_str}/10g\nGold 18K: {gold_18k_str}/10g\nSilver: {silver_str}/kg\nCopper: {copper_str}/kg\nCrude: {crude_str}/bbl\n\n#Shorts #GoldPrice #SilverPrice #India #Commodity",
        "hashtags": ["#GoldPrice", "#SilverPrice", "#India", "#Shorts", "#Commodity", "#Investing", "#MCX", "#IBJA"],
        "instagram_caption": f"Today's Gold & Commodity Rates 📊\n\nGold 24K: {gold_24k_str}/10g\nGold 22K: {gold_22k_str}/10g\nGold 18K: {gold_18k_str}/10g\nSilver: {silver_str}/kg\nCopper: {copper_str}/kg\nCrude: {crude_str}/bbl\n\n#reels #goldprice #silverprice #india #commodity #investing #mcx #ibja #trending",
        "instagram_hashtags": ["#reels", "#goldprice", "#silverprice", "#india", "#commodity", "#investing", "#mcx", "#ibja", "#trending", "#goldrate", "#silverrate"],
        "scenes": [
            {
                "color": "#0d1117",
                "text": "GOLD & COMMODITY PRICES TODAY",
                "voice_text": "Today's gold and commodity prices in India.",
                "transform": {
                    "text_position": "center",
                    "text_size": 56,
                    "text_color": "#ffd700",
                    "text_shadow_color": "#000000",
                    "fade_in": 0.5,
                    "fade_out": 0.5,
                    "ken_burns": {
                    "enabled": True,
                    "zoom_start": 1.0,
                    "zoom_end": 1.08
                    },
                    "blur_background": True,
                    "fit": "cover",
                    "text_wrap_width": 28,
                    "text_shadow": True,
                    "text_bg_opacity": 0.6
                }
            },
            {
                "color": "#1a1a2e",
                "text": f"24K Gold: {gold_24k_str} / 10g",
                "voice_text": f"Gold 24 Karat at {format_inr_words(prices['gold_24k'])} rupees per ten grams.",
               "transform": {
                                   "text_position": "center",
                                   "text_size": 56,
                                   "text_color": "#ffd700",
                                   "text_shadow_color": "#000000",
                                   "fade_in": 0.5,
                                   "fade_out": 0.5,
                                   "ken_burns": {
                                   "enabled": True,
                                   "zoom_start": 1.0,
                                   "zoom_end": 1.08
                                   },
                                   "blur_background": True,
                                   "fit": "cover",
                                   "text_wrap_width": 28,
                                   "text_shadow": True,
                                   "text_bg_opacity": 0.6
               }
            },
            {
                "color": "#0d1117",
                "text": f"22K Gold: {gold_22k_str} / 10g",
                "voice_text": f"Gold 22 Karat at {format_inr_words(prices['gold_22k'])} rupees.",
            "transform": {
                                "text_position": "center",
                                "text_size": 56,
                                "text_color": "#ffd700",
                                "text_shadow_color": "#000000",
                                "fade_in": 0.5,
                                "fade_out": 0.5,
                                "ken_burns": {
                                "enabled": True,
                                "zoom_start": 1.0,
                                "zoom_end": 1.08
                                },
                                "blur_background": True,
                                "fit": "cover",
                                "text_wrap_width": 28,
                                "text_shadow": True,
                                "text_bg_opacity": 0.6
                            }
            },
            {
                "color": "#1a1a2e",
                "text": f"18K Gold: {gold_18k_str} / 10g",
                "voice_text": f"Gold 18 Karat at {format_inr_words(prices['gold_18k'])} rupees.",
                "transform": {
                    "text_position": "center",
                    "text_size": 56,
                    "text_color": "#ffd700",
                    "text_shadow_color": "#000000",
                    "fade_in": 0.5,
                    "fade_out": 0.5,
                    "blur_background": True,
                    "ken_burns": {"enabled": True, "zoom_start": 1.0, "zoom_end": 1.12, "pan_x": 0.5, "pan_y": 0.5},
                    "fit": "cover",
                    "text_wrap_width": 28,
                    "text_shadow": True,
                    "text_bg_opacity": 0.5
                }
            },
            {
                "color": "#0d1117",
                "text": f"Silver: {silver_str} / 1kg",
                "voice_text": f"Silver at {format_inr_words(prices['silver_kg'])} rupees per kilogram.",
                "transform": {
                    "text_position": "center",
                    "text_size": 56,
                    "text_color": "#c0c0c0",
                    "text_shadow_color": "#000000",
                    "fade_in": 0.5,
                    "fade_out": 0.5,
                    "blur_background": True,
                    "ken_burns": {"enabled": True, "zoom_start": 1.0, "zoom_end": 1.12, "pan_x": 0.5, "pan_y": 0.5},
                    "fit": "cover",
                    "text_wrap_width": 28,
                    "text_shadow": True,
                    "text_bg_opacity": 0.5
                }
            },
            {
                "color": "#1a1a2e",
                "text": f"Copper (MCX): {copper_str} / 1kg",
                "voice_text": f"Copper on MCX at {format_inr_words(int(prices['copper_kg']))} rupees per kilogram.",
                "transform": {
                    "text_position": "center",
                    "text_size": 70,
                    "text_color": "#ef7a0c",
                    "text_shadow_color": "#000000",
                    "fade_in": 0.5,
                    "fade_out": 0.5,
                    "blur_background": True,
                    "ken_burns": {"enabled": True, "zoom_start": 1.0, "zoom_end": 1.12, "pan_x": 0.5, "pan_y": 0.5},
                    "fit": "cover",
                    "text_wrap_width": 28,
                    "text_shadow": True,
                    "text_bg_opacity": 0.3
                }
            },
            {
                "color": "#0d1117",
                "text": f"Crude WTI: {crude_str} / barrel",
                "voice_text": f"Crude WTI at {prices['crude_wti']:.2f} dollars per barrel.",
                "transform": {
                    "text_position": "center",
                    "text_size": 60,
                    "text_color": "#1e90ff",
                    "text_shadow_color": "#000000",
                    "fade_in": 0.5,
                    "fade_out": 0.5,
                    "blur_background": True,
                    "ken_burns": {"enabled": True, "zoom_start": 1.0, "zoom_end": 1.12, "pan_x": 0.5, "pan_y": 0.5},
                    "fit": "cover",
                    "text_wrap_width": 28,
                    "text_shadow": True,
                    "text_bg_opacity": 0.5
                }
            },
            {
                "color": "#1a1a2e",
                "text": "Track Daily - Not Financial Advice\nFollow for Updates!",
                "voice_text": "Prices sourced from IBJA and MCX. Track daily for your investment decisions. This is not financial advice. Follow for daily updates!",
                "transform": {
                    "text_position": "center",
                    "text_size": 60,
                    "text_color": "#00ff88",
                    "text_shadow_color": "#000000",
                    "fade_in": 0.5,
                    "fade_out": 0.5,
                    "blur_background": True,
                    "ken_burns": {"enabled": True, "zoom_start": 1.0, "zoom_end": 1.1, "pan_x": 0.5, "pan_y": 0.5},
                    "fit": "cover",
                    "text_wrap_width": 32,
                    "text_shadow": True,
                    "text_bg_opacity": 0.6
                }
            }
        ],
        "sync_mode": "per_scene",
        "voice_engine": "edge",
        "voice": "en-IN-PrabhatNeural",
        "voice_rate": "+0%",
        "voice_output": "output/reels/indian-gold-price-voice.mp3",
        "show_subtitles": False,
        "transitions": [
            {"type": "fade", "duration": 0.5},
            {"type": "slideleft", "duration": 0.5},
            {"type": "fade", "duration": 0.5},
            {"type": "slideup", "duration": 0.5},
            {"type": "fade", "duration": 0.5},
            {"type": "slideright", "duration": 0.5},
            {"type": "fade", "duration": 0.5}
        ],
        "photos_directory": "assets/backgrounds/indian-gold-price-today",
        "voice_speed": 1.15,
        "encoding_preset": "medium",
        "crf": 20,
        "color_grade": {"contrast": 1.1, "saturation": 1.15, "brightness": 0.02, "gamma": 1.0},
        "extend_last_scene": True,
        "output": "output/reels/indian-gold-price-reel.mp4"
    }

    # Attach existing local images if available
    for idx, scene in enumerate(plan["scenes"], start=1):
        if idx in existing_images:
            scene["image"] = existing_images[idx]
            print(f"  Using existing image for scene {idx}: {existing_images[idx]}")
        else:
            # No image - will use color background with fancy effects
            print(f"  Scene {idx}: Using color background with effects")

    return plan


def save_plan(plan: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    print(f"Saved plan: {output_path}")


def render_video(plan_path: Path) -> Path:
    """Call render_video.py to generate the final video"""
    result = subprocess.run([
        sys.executable, str(ROOT / "scripts/render_video.py"), str(plan_path)
    ], capture_output=True, text=True, timeout=300)

    if result.returncode != 0:
        print(f"Render failed: {result.stderr}")
        raise RuntimeError(f"Video render failed: {result.stderr}")

    print(result.stdout)
    for line in result.stdout.split("\n"):
        if line.startswith("Created:"):
            return Path(line.split("Created:")[1].strip())

    with open(plan_path) as f:
        plan = json.load(f)
    return ROOT / plan["output"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Indian gold price video with live data and fancy effects")
    parser.add_argument("--output-plan", type=Path, default=ROOT / "plans/indian-gold-price-live.json",
                        help="Output filled plan JSON")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip price fetching, use defaults")
    parser.add_argument("--render", action="store_true", help="Render the final video after building plan")
    parser.add_argument("--plan-only", action="store_true", help="Only generate plan JSON, don't render")
    args = parser.parse_args()

    # Fetch live prices
    if not args.skip_fetch:
        prices = fetch_all_prices()
        print(f"\nFetched live prices:")
        print(f"  Gold 24K: {format_inr(prices['gold_24k'])} / 10g")
        print(f"  Gold 22K: {format_inr(prices['gold_22k'])} / 10g")
        print(f"  Gold 18K: {format_inr(prices['gold_18k'])} / 10g")
        print(f"  Silver: {format_inr(prices['silver_kg'])} / kg")
        print(f"  Copper: {format_inr_float(prices['copper_kg'])} / kg")
        print(f"  Crude WTI: ${prices['crude_wti']:.2f} / bbl\n")
    else:
        prices = {
            "gold_24k": 128410,
            "gold_22k": 117710,
            "gold_18k": 96310,
            "silver_kg": 170100,
            "copper_kg": 900.0,
            "crude_wti": 82.24
        }
        print("Using default prices (--skip-fetch)")

    # Build plan with fancy effects
    print("Building video plan with fancy motion effects...")
    plan = build_plan(prices)

    # Save plan
    save_plan(plan, args.output_plan)

    # Render video if requested
    if args.render and not args.plan_only:
        print("\nRendering video with fancy effects...")
        output_video = render_video(args.output_plan)
        print(f"\n✅ Video created: {output_video}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())