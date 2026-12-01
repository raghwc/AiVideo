#!/usr/bin/env python3
"""
Example usage scripts for the AI Video Generator.

Run this script to see various examples of generating videos.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "generate_video.py"


def run_example(name: str, cmd: list[str]):
    """Run an example command."""
    print(f"\n{'='*60}")
    print(f"Example: {name}")
    print(f"{'='*60}")
    print(f"Command: {' '.join(cmd)}")
    print("-" * 60)
    try:
        subprocess.run(cmd, check=True, cwd=ROOT)
        print(f"\n✓ {name} completed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"\n✗ {name} failed: {e}")
    except FileNotFoundError:
        print(f"\n✗ generate_video.py not found. Run from project root.")


def main():
    print("AI Video Generator - Examples")
    print("=" * 60)

    # Check if generator exists
    if not GENERATOR.exists():
        print("Error: generate_video.py not found!")
        print("Please run this script from the project root directory.")
        return 1

    # Check required files
    avatar = ROOT / "output/avatar.mov"
    voice = ROOT / "output/myvoice.wav"

    if not avatar.exists():
        print(f"Warning: Avatar video not found at {avatar}")
        print("You'll need to provide --avatar path when running examples.")

    if not voice.exists():
        print(f"Warning: Voice sample not found at {voice}")
        print("You'll need to provide --voice path when running examples.")

    print("\nAvailable examples:")
    print("  1. Basic English video")
    print("  2. Hindi video")
    print("  3. Custom output name")
    print("  4. Use Wav2Lip (fallback)")
    print("  5. Skip final rendering")
    print("  6. Custom avatar and voice")
    print("  7. Long text example")

    choice = input("\nEnter example number (1-7) or 'all' to run all: ").strip()

    examples = {
        "1": ("Basic English", [
            sys.executable, str(GENERATOR),
            "--text", "Hello! This is my AI clone speaking. I can say anything you type."
        ]),
        "2": ("Hindi Video", [
            sys.executable, str(GENERATOR),
            "--text", "नमस्ते! मैं आपका AI क्लोन हूँ। मैं हिंदी में बोल सकता हूँ।",
            "--language", "hi",
            "--output", "hindi_demo"
        ]),
        "3": ("Custom Output Name", [
            sys.executable, str(GENERATOR),
            "--text", "Welcome to my YouTube channel! Don't forget to subscribe.",
            "--output", "youtube_intro"
        ]),
        "4": ("Use Wav2Lip (Fallback)", [
            sys.executable, str(GENERATOR),
            "--text", "This uses Wav2Lip instead of EchoMimic_v3.",
            "--no-echomimic",
            "--output", "wav2lip_demo"
        ]),
        "5": ("Skip Final Render", [
            sys.executable, str(GENERATOR),
            "--text", "This only generates the lip-synced video without captions.",
            "--no-render",
            "--output", "lipsync_only"
        ]),
        "6": ("Custom Avatar & Voice", [
            sys.executable, str(GENERATOR),
            "--text", "Using custom avatar and voice files.",
            "--avatar", "output/avatar.mov",
            "--voice", "output/myvoice.wav",
            "--output", "custom_files"
        ]),
        "7": ("Long Text", [
            sys.executable, str(GENERATOR),
            "--text", "This is a longer text example to demonstrate how the system handles extended speech. The voice cloning will maintain consistency throughout the entire duration, and the lip-sync will match the audio perfectly.",
            "--output", "long_text_demo"
        ]),
    }

    if choice == "all":
        for key, (name, cmd) in examples.items():
            run_example(name, cmd)
    elif choice in examples:
        name, cmd = examples[choice]
        run_example(name, cmd)
    else:
        print(f"Invalid choice: {choice}")
        return 1

    print("\n" + "=" * 60)
    print("Examples complete!")
    print("Check the output/ directory for generated videos.")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())