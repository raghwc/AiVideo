#!/usr/bin/env python3
"""
Fetch live Indian gold/silver/copper/crude prices, fill template, download images, render video.

Usage:
  python3 scripts/indian_gold_price_video.py [--template plans/indian-gold-price-template.json] [--apply] [--render]

Data Sources:
  - Gold/Silver: goodreturns.in, moneycontrol.com, ibjarates.com
  - Copper: MCX (moneycontrol, investing.com)
  - Crude WTI: investing.com, oilprice.com
"""

from __future__ import annotations

import argparse
import json
import re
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
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch_goodreturns_gold() -> dict:
    """Fetch gold/silver rates from goodreturns.in"""
    try:
        url = "https://www.goodreturns.in/gold-rate/"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        html = resp.text

        # Extract prices using regex patterns for the table
        data = {}

        # Gold 24K (usually first row)
        match = re.search(r'24\s*K.*?₹\s*([\d,]+)', html, re.IGNORECASE | re.DOTALL)
        if match:
            data["gold_24k"] = int(match.group(1).replace(",", ""))

        # Gold 22K
        match = re.search(r'22\s*K.*?₹\s*([\d,]+)', html, re.IGNORECASE | re.DOTALL)
        if match:
            data["gold_22k"] = int(match.group(1).replace(",", ""))

        # Gold 18K
        match = re.search(r'18\s*K.*?₹\s*([\d,]+)', html, re.IGNORECASE | re.DOTALL)
        if match:
            data["gold_18k"] = int(match.group(1).replace(",", ""))

        # Silver (per kg)
        match = re.search(r'Silver.*?₹\s*([\d,]+)', html, re.IGNORECASE | re.DOTALL)
        if match:
            data["silver_kg"] = int(match.group(1).replace(",", ""))

        return data
    except Exception as e:
        print(f"  goodreturns error: {e}")
        return {}


def fetch_moneycontrol_commodities() -> dict:
    """Fetch copper and crude from moneycontrol.com"""
    try:
        url = "https://www.moneycontrol.com/commodities/"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        html = resp.text

        data = {}

        # Copper MCX - look for copper futures
        match = re.search(r'Copper.*?₹\s*([\d,]+\.?\d*)', html, re.IGNORECASE | re.DOTALL)
        if match:
            data["copper_kg"] = float(match.group(1).replace(",", ""))

        # Crude WTI
        match = re.search(r'Crude.*?WTI.*?\$\s*([\d,]+\.?\d*)', html, re.IGNORECASE | re.DOTALL)
        if match:
            data["crude_wti"] = float(match.group(1).replace(",", ""))

        return data
    except Exception as e:
        print(f"  moneycontrol error: {e}")
        return {}


def fetch_investing_commodities() -> dict:
    """Fetch copper and crude from investing.com as fallback"""
    try:
        # Copper
        url = "https://www.investing.com/commodities/copper"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        html = resp.text

        data = {}
        match = re.search(r'data-test="instrument-price-last">([\d,]+\.?\d*)<', html)
        if match:
            data["copper_kg"] = float(match.group(1).replace(",", ""))

        # Crude WTI
        url = "https://www.investing.com/commodities/crude-oil"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        html = resp.text

        match = re.search(r'data-test="instrument-price-last">([\d,]+\.?\d*)<', html)
        if match:
            data["crude_wti"] = float(match.group(1).replace(",", ""))

        return data
    except Exception as e:
        print(f"  investing.com error: {e}")
        return {}


def fetch_all_prices() -> dict:
    """Fetch all commodity prices from multiple sources with fallbacks"""
    print("Fetching live commodity prices...")

    # Try goodreturns for gold/silver
    gold_data = fetch_goodreturns_gold()
    time.sleep(1)

    # Try moneycontrol for copper/crude
    mc_data = fetch_moneycontrol_commodities()
    time.sleep(1)

    # Fallback to investing.com
    inv_data = fetch_investing_commodities()

    # Merge with fallbacks
    result = {}

    # Gold prices (per 10g in INR)
    result["gold_24k"] = gold_data.get("gold_24k") or 125230
    result["gold_22k"] = gold_data.get("gold_22k") or 114790
    result["gold_18k"] = gold_data.get("gold_18k") or 93920

    # Silver (per kg in INR)
    result["silver_kg"] = gold_data.get("silver_kg") or 175000

    # Copper (per kg in INR) - MCX
    result["copper_kg"] = mc_data.get("copper_kg") or inv_data.get("copper_kg") or 1152.0

    # Crude WTI (per barrel in USD)
    result["crude_wti"] = mc_data.get("crude_wti") or inv_data.get("crude_wti") or 82.40

    return result


def format_inr(amount: int) -> str:
    """Format integer as Indian rupee string with commas"""
    return f"₹{amount:,}"


def format_inr_float(amount: float) -> str:
    """Format float as Indian rupee string with commas"""
    return f"₹{amount:,.2f}"


def load_template(template_path: Path) -> dict:
    """Load the JSON template"""
    with open(template_path, "r", encoding="utf-8") as f:
        return json.load(f)


def fill_template(template: dict, prices: dict) -> dict:
    """Fill template with live prices"""
    plan = json.loads(json.dumps(template))  # Deep copy

    # Update scene texts with live prices
    for scene in plan.get("scenes", []):
        text = scene.get("text", "")

        # Replace placeholders with actual prices
        text = text.replace("₹1,25,230", format_inr(prices["gold_24k"]))
        text = text.replace("₹1,14,790", format_inr(prices["gold_22k"]))
        text = text.replace("₹93,920", format_inr(prices["gold_18k"]))
        text = text.replace("₹1,75,000", format_inr(prices["silver_kg"]))
        text = text.replace("₹1,152", format_inr_float(prices["copper_kg"]))
        text = text.replace("$82.40", f"${prices['crude_wti']:.2f}")

        scene["text"] = text

    # Update voice text
    voice_text = plan.get("voice_text", "")
    voice_text = voice_text.replace("one lakh twenty five thousand two hundred thirty", format_inr_words(prices["gold_24k"]))
    voice_text = voice_text.replace("one lakh fourteen thousand seven hundred ninety", format_inr_words(prices["gold_22k"]))
    voice_text = voice_text.replace("ninety three thousand nine hundred twenty", format_inr_words(prices["gold_18k"]))
    voice_text = voice_text.replace("one lakh seventy five thousand", format_inr_words(prices["silver_kg"]))
    voice_text = voice_text.replace("one thousand one hundred fifty two", format_inr_words(int(prices["copper_kg"])))
    voice_text = voice_text.replace("eighty two dollars forty cents", f"{prices['crude_wti']:.2f} dollars")
    plan["voice_text"] = voice_text

    # Update youtube title and description
    plan["youtube_title"] = plan["youtube_title"].replace("₹1,25,230", format_inr(prices["gold_24k"])).replace("₹1,75,000", format_inr(prices["silver_kg"]))
    plan["youtube_description"] = plan["youtube_description"].replace("₹1,25,230", format_inr(prices["gold_24k"])).replace("₹1,14,790", format_inr(prices["gold_22k"])).replace("₹93,920", format_inr(prices["gold_18k"])).replace("₹1,75,000", format_inr(prices["silver_kg"])).replace("₹1,152", format_inr_float(prices["copper_kg"])).replace("$82.40", f"${prices['crude_wti']:.2f}")

    return plan


def format_inr_words(amount: int) -> str:
    """Convert INR amount to words for voice"""
    # Simple conversion for common amounts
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


def number_to_words(n: int) -> str:
    """Convert number to words (simplified for Indian numbers)"""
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


def download_scene_images(plan: dict, out_dir: Path, apply: bool = False) -> dict:
    """Download images for each scene using Bing/DuckDuckGo"""
    # Import the existing download logic
    sys.path.insert(0, str(ROOT / "scripts"))
    from download_scene_images import pick_unique_image, dupe_filter, bing_image_urls, duckduckgo_image_urls, file_sha256, slugify

    out_dir.mkdir(parents=True, exist_ok=True)

    # Collect existing hashes to avoid duplicates
    existing_hashes: set[str] = set()
    for img in out_dir.glob("scene-*-1.*"):
        try:
            existing_hashes.add(file_sha256(img))
        except OSError:
            pass

    DEFAULT_EXCLUDE_HOSTS = ["i.ytimg.com", "img.youtube.com", "yt3.ggpht.com"]

    for index, scene in enumerate(plan.get("scenes", []), start=1):
        query = scene.get("image_query", "")
        if not query:
            continue

        print(f"Scene {index}: Searching for '{query}'")

        candidates = dupe_filter(
            bing_image_urls(query, limit=20) or duckduckgo_image_urls(query, limit=20),
            DEFAULT_EXCLUDE_HOSTS,
        )
        print(f"  {len(candidates)} candidates")

        for url in candidates:
            target = out_dir / f"scene-{index:02d}-1"
            # Download with PIL for EXIF cleanup
            try:
                resp = requests.get(url, headers=HEADERS, timeout=25, stream=True)
                if resp.status_code != 200:
                    continue
                content_type = resp.headers.get("content-type", "")
                if "image" not in content_type:
                    continue

                if "webp" in content_type.lower():
                    suffix = ".webp"
                elif "png" in content_type.lower():
                    suffix = ".png"
                elif "gif" in content_type.lower():
                    continue
                else:
                    suffix = ".jpg"

                target = target.with_suffix(suffix)
                data = b""
                for chunk in resp.iter_content(chunk_size=32768):
                    data += chunk
                    if len(data) > 12 * 1024 * 1024:
                        break
                if len(data) < 20_000:
                    continue

                # Clean with PIL
                try:
                    from PIL import Image
                    from io import BytesIO
                    img = Image.open(BytesIO(data))
                    clean = BytesIO()
                    if img.mode in ('RGBA', 'P'):
                        img.save(clean, format=img.format or 'PNG')
                    else:
                        img.save(clean, format=img.format or 'JPEG', quality=95)
                    target.write_bytes(clean.getvalue())
                except ImportError:
                    target.write_bytes(data)

                digest = file_sha256(target)
                if digest in existing_hashes:
                    target.unlink(missing_ok=True)
                    continue

                # Check dimensions
                import subprocess
                ffmpeg = ROOT / "bin" / "ffmpeg"
                binary = str(ffmpeg) if ffmpeg.exists() else "ffmpeg"
                result = subprocess.run([binary, "-hide_banner", "-i", str(target)],
                                      capture_output=True, text=True, timeout=30)
                match = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", result.stderr)
                if not match or int(match.group(1)) < 640:
                    target.unlink(missing_ok=True)
                    continue

                existing_hashes.add(digest)
                print(f"  saved {target.relative_to(ROOT)} ({match.group(1)}x{match.group(2)})")

                if apply:
                    scene["image"] = str(target.relative_to(ROOT))
                    transform = scene.setdefault("transform", {})
                    transform.setdefault("blur_background", True)
                    transform.setdefault("ken_burns", {
                        "enabled": True, "zoom_start": 1.0, "zoom_end": 1.12,
                        "pan_x": 0.5, "pan_y": 0.5,
                    })
                break
            except Exception as e:
                print(f"  download error: {e}")
                continue

    return plan


def save_plan(plan: dict, output_path: Path) -> None:
    """Save filled plan to JSON"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    print(f"Saved plan: {output_path}")


def render_video(plan_path: Path) -> Path:
    """Call render_video.py to generate the final video"""
    import subprocess
    result = subprocess.run([
        sys.executable, str(ROOT / "scripts/render_video.py"), str(plan_path)
    ], capture_output=True, text=True, timeout=300)

    if result.returncode != 0:
        print(f"Render failed: {result.stderr}")
        raise RuntimeError(f"Video render failed: {result.stderr}")

    print(result.stdout)
    # Extract output path from stdout
    for line in result.stdout.split("\n"):
        if line.startswith("Created:"):
            return Path(line.split("Created:")[1].strip())

    # Fallback: check plan for output path
    with open(plan_path) as f:
        plan = json.load(f)
    return ROOT / plan["output"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Indian gold price video with live data")
    parser.add_argument("--template", type=Path, default=ROOT / "plans/indian-gold-price-template.json",
                        help="Template JSON file")
    parser.add_argument("--output-plan", type=Path, default=ROOT / "plans/indian-gold-price-filled.json",
                        help="Output filled plan JSON")
    parser.add_argument("--images-dir", type=Path, default=ROOT / "assets/backgrounds/indian-gold-price-today",
                        help="Directory to save downloaded images")
    parser.add_argument("--apply", action="store_true", help="Write image paths into the plan")
    parser.add_argument("--render", action="store_true", help="Render the final video after filling template")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip price fetching, use template defaults")
    args = parser.parse_args()

    # Load template
    template = load_template(args.template)

    # Fetch live prices
    if not args.skip_fetch:
        prices = fetch_all_prices()
        print(f"\nFetched prices:")
        print(f"  Gold 24K: {format_inr(prices['gold_24k'])} / 10g")
        print(f"  Gold 22K: {format_inr(prices['gold_22k'])} / 10g")
        print(f"  Gold 18K: {format_inr(prices['gold_18k'])} / 10g")
        print(f"  Silver: {format_inr(prices['silver_kg'])} / kg")
        print(f"  Copper: {format_inr_float(prices['copper_kg'])} / kg")
        print(f"  Crude WTI: ${prices['crude_wti']:.2f} / bbl\n")
    else:
        prices = {
            "gold_24k": 125230,
            "gold_22k": 114790,
            "gold_18k": 93920,
            "silver_kg": 175000,
            "copper_kg": 1152.0,
            "crude_wti": 82.40
        }
        print("Using template default prices (--skip-fetch)")

    # Fill template with live prices
    plan = fill_template(template, prices)

    # Download images for scenes
    print("Downloading scene images...")
    plan = download_scene_images(plan, args.images_dir, apply=args.apply)

    # Save filled plan
    save_plan(plan, args.output_plan)

    # Render video if requested
    if args.render:
        print("\nRendering video...")
        output_video = render_video(args.output_plan)
        print(f"\n✅ Video created: {output_video}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())