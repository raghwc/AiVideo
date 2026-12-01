#!/usr/bin/env python3
"""
Fetch background images from web search for video generation.

Uses DuckDuckGo HTML scraping (no API key needed) to find relevant images
based on text content/keywords.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import List, Optional

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
BG_DIR = ROOT / "assets/backgrounds/auto"
BG_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


def extract_keywords(text: str, max_keywords: int = 5) -> List[str]:
    """Extract relevant keywords from text for image search."""
    # Remove common stop words
    stop_words = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "will", "would",
        "could", "should", "may", "might", "must", "can", "i", "you", "he",
        "she", "it", "we", "they", "my", "your", "his", "her", "its", "our",
        "their", "me", "him", "us", "them", "this", "that", "these", "those",
        "am", "is", "are", "was", "were", "be", "been", "being"
    }
    
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    keywords = [w for w in words if w not in stop_words]
    
    # Count frequency and return top keywords
    from collections import Counter
    freq = Counter(keywords)
    return [w for w, _ in freq.most_common(max_keywords)]


def search_duckduckgo_images(query: str, max_results: int = 5) -> List[str]:
    """Search DuckDuckGo for images and return URLs."""
    url = f"https://duckduckgo.com/html/?q={urllib.parse.quote(query + ' background')}"
    
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # Find image results
        images = []
        for img in soup.find_all("img", class_=re.compile(r"result")):
            src = img.get("src") or img.get("data-src")
            if src and src.startswith("http"):
                images.append(src)
        
        # Also check for images in result containers
        for result in soup.find_all("a", class_="result__snippet"):
            img = result.find("img")
            if img:
                src = img.get("src") or img.get("data-src")
                if src and src.startswith("http"):
                    images.append(src)
        
        return images[:max_results]
    except Exception as e:
        print(f"DuckDuckGo search failed: {e}")
        return []


def search_bing_images(query: str, max_results: int = 5) -> List[str]:
    """Search Bing for images (alternative)."""
    url = f"https://www.bing.com/images/search?q={urllib.parse.quote(query + ' background')}&form=HDRSC2"
    
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, "html.parser")
        
        images = []
        for img in soup.find_all("img", class_="mimg"):
            src = img.get("src") or img.get("data-src")
            if src and src.startswith("http"):
                images.append(src)
        
        return images[:max_results]
    except Exception as e:
        print(f"Bing search failed: {e}")
        return []


def download_image(url: str, output_path: Path) -> bool:
    """Download an image from URL."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15, stream=True)
        if resp.status_code == 200:
            content_type = resp.headers.get("content-type", "")
            if "image" in content_type:
                with open(output_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                return True
    except Exception as e:
        print(f"Failed to download {url}: {e}")
    return False


def fetch_backgrounds(
    text: str,
    num_images: int = 3,
    output_dir: Optional[Path] = None,
) -> List[Path]:
    """
    Fetch background images based on text content.
    
    Args:
        text: Input text to extract keywords from
        num_images: Number of background images to fetch
        output_dir: Directory to save images (default: assets/backgrounds/auto)
    
    Returns:
        List of paths to downloaded images
    """
    output_dir = output_dir or BG_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Extract keywords
    keywords = extract_keywords(text)
    print(f"Keywords extracted: {keywords}")
    
    if not keywords:
        keywords = ["abstract", "background"]
    
    # Search for images
    all_images = []
    for kw in keywords[:3]:
        query = f"{kw} professional background"
        print(f"Searching: {query}")
        
        # Try DuckDuckGo first
        urls = search_duckduckgo_images(query, max_results=3)
        if not urls:
            urls = search_bing_images(query, max_results=3)
        
        for url in urls:
            all_images.append((kw, url))
        
        time.sleep(1)  # Be polite
    
    # Download images
    downloaded = []
    for i, (kw, url) in enumerate(all_images[:num_images]):
        ext = ".jpg"
        if url.lower().endswith((".png", ".webp")):
            ext = ".png"
        output_path = output_dir / f"bg_{kw}_{i}{ext}"
        
        if download_image(url, output_path):
            downloaded.append(output_path)
            print(f"Downloaded: {output_path}")
        else:
            print(f"Failed: {url}")
    
    return downloaded


def create_video_plan_with_backgrounds(
    text: str,
    background_images: List[Path],
    avatar_video: Path,
    output_path: Path,
    duration_per_scene: float = 5.0,
) -> dict:
    """
    Create a video plan using fetched backgrounds + avatar video.
    
    Alternates between background images and avatar video scenes.
    """
    # Resolve paths relative to ROOT
    try:
        avatar_rel = avatar_video.resolve().relative_to(ROOT.resolve())
    except ValueError:
        avatar_rel = avatar_video
    
    bg_rel = []
    for img in background_images:
        try:
            bg_rel.append(img.resolve().relative_to(ROOT.resolve()))
        except ValueError:
            bg_rel.append(img)
    
    # Output video path (in output/ directory)
    if output_path.suffix == ".json":
        output_video = ROOT / "output" / output_path.with_suffix(".mp4").name
    else:
        output_video = ROOT / "output" / output_path.name
    
    scenes = []
    
    for i, bg_img in enumerate(bg_rel):
        # Background scene
        scenes.append({
            "image": str(bg_img),
            "duration": duration_per_scene,
            "text": f"Scene {i+1}",
            "transform": {
                "ken_burns": {"enabled": True, "zoom_start": 1.0, "zoom_end": 1.15},
                "fade_in": 0.5,
                "fade_out": 0.5,
            }
        })
        
        # Avatar scene (lip-synced video)
        scenes.append({
            "video": str(avatar_rel),
            "duration": duration_per_scene,
            "text": text if i == len(bg_rel) - 1 else "",
            "transform": {
                "zoom": 1.03,
                "fade_in": 0.5,
                "fade_out": 0.5,
            }
        })
    
    plan = {
        "width": 1280,
        "height": 720,
        "fps": 30,
        "scenes": scenes,
        "output": str(output_video.relative_to(ROOT)),
        "transitions": [{"type": "fade", "duration": 0.5}] * (len(scenes) - 1),
    }
    
    return plan


def main():
    parser = argparse.ArgumentParser(description="Fetch background images for video")
    parser.add_argument("--text", required=True, help="Text to extract keywords from")
    parser.add_argument("--num-images", type=int, default=3, help="Number of images to fetch")
    parser.add_argument("--output-dir", type=Path, help="Output directory for images")
    parser.add_argument("--create-plan", action="store_true", help="Also create video plan")
    parser.add_argument("--avatar-video", type=Path, help="Avatar video for plan")
    parser.add_argument("--plan-output", type=Path, help="Output path for plan JSON")
    
    args = parser.parse_args()
    
    print(f"Fetching backgrounds for: {args.text[:100]}...")
    
    images = fetch_backgrounds(args.text, args.num_images, args.output_dir)
    
    print(f"\nDownloaded {len(images)} images:")
    for img in images:
        print(f"  {img}")
    
    if args.create_plan and args.avatar_video and args.plan_output:
        plan = create_video_plan_with_backgrounds(
            args.text, images, args.avatar_video, args.plan_output
        )
        args.plan_output.write_text(json.dumps(plan, indent=2))
        print(f"\nVideo plan saved to: {args.plan_output}")


if __name__ == "__main__":
    main()