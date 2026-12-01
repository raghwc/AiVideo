#!/usr/bin/env python3
"""
AI Video Generator - Text to Lip-Synced Video with Voice Cloning

This application:
1. Clones your voice using Coqui TTS (XTTS v2)
2. Generates speech from text using your cloned voice
3. Applies lip-sync using EchoMimic_v3 to your avatar video
4. Outputs a final video with your clone speaking the text
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

import torch
import torchaudio

# Set Coqui TTS license agreement non-interactively
os.environ["COQUI_TOS_AGREED"] = "1"

from TTS.api import TTS


ROOT = Path(__file__).resolve().parent
DEFAULT_AVATAR = ROOT / "output/avatar.mov"
DEFAULT_VOICE_SAMPLE = ROOT / "output/myvoice.wav"
DEFAULT_OUTPUT_DIR = ROOT / "output"
ECHOMIMIC_DIR = ROOT / "lipsync/EchoMimic_v3"


class VoiceCloner:
    """Handles voice cloning using Coqui TTS XTTS v2."""

    def __init__(self, device: str = "cpu"):
        self.device = device
        self.tts = None
        self._init_tts()

    def _init_tts(self):
        """Initialize the TTS model with XTTS v2 for voice cloning."""
        print("Loading XTTS v2 model for voice cloning...")
        self.tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(self.device)
        print("XTTS v2 model loaded successfully!")

    def clone_voice(
        self,
        text: str,
        speaker_wav: Path,
        output_path: Path,
        language: str = "en",
    ) -> Path:
        """
        Generate speech with cloned voice.

        Args:
            text: Text to synthesize
            speaker_wav: Path to reference voice sample (your voice)
            output_path: Where to save the generated audio
            language: Language code (en, hi, etc.)

        Returns:
            Path to generated audio file
        """
        if not speaker_wav.exists():
            raise FileNotFoundError(f"Speaker reference not found: {speaker_wav}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        print(f"Generating speech with cloned voice...")
        print(f"Text: {text[:100]}..." if len(text) > 100 else f"Text: {text}")

        self.tts.tts_to_file(
            text=text,
            speaker_wav=str(speaker_wav),
            language=language,
            file_path=str(output_path),
        )

        print(f"Generated cloned voice: {output_path}")
        return output_path


class EchoMimicLipSync:
    """Handles lip-sync using EchoMimic_v3."""

    def __init__(self, device: str = "cpu"):
        self.device = device
        self.echomimic_path = ECHOMIMIC_DIR

    def is_available(self) -> bool:
        """Check if EchoMimic_v3 is installed."""
        return (self.echomimic_path / "inference.py").exists()

    def setup(self) -> bool:
        """Set up EchoMimic_v3 if not already installed."""
        if self.is_available():
            print("EchoMimic_v3 already installed")
            return True

        print("Setting up EchoMimic_v3...")
        try:
            # Clone EchoMimic_v3
            subprocess.run(
                ["git", "clone", "https://github.com/antgroup/EchoMimic_v3.git", str(self.echomimic_path)],
                check=True,
                cwd=ROOT,
            )

            # Install dependencies
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                check=True,
                cwd=self.echomimic_path,
            )

            # Download model checkpoints
            self._download_checkpoints()

            print("EchoMimic_v3 setup complete!")
            return True
        except subprocess.CalledProcessError as e:
            print(f"Failed to set up EchoMimic_v3: {e}")
            return False

    def _download_checkpoints(self):
        """Download EchoMimic_v3 model checkpoints."""
        checkpoints_dir = self.echomimic_path / "checkpoints"
        checkpoints_dir.mkdir(parents=True, exist_ok=True)

        # EchoMimic_v3 checkpoints - these would need to be downloaded
        # from the official repository or Hugging Face
        print("Note: EchoMimic_v3 checkpoints need to be downloaded manually")
        print("Visit: https://github.com/antgroup/EchoMimic_v3 for checkpoint links")

    def run_lipsync(
        self,
        video_path: Path,
        audio_path: Path,
        output_path: Path,
    ) -> Path:
        """
        Run lip-sync on video with audio.

        Args:
            video_path: Path to avatar video
            audio_path: Path to generated audio
            output_path: Where to save lip-synced video

        Returns:
            Path to lip-synced video
        """
        if not self.is_available():
            raise RuntimeError("EchoMimic_v3 not installed. Run setup() first.")

        if not video_path.exists():
            raise FileNotFoundError(f"Video not found: {video_path}")
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio not found: {audio_path}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # EchoMimic_v3 inference command
        # The exact command depends on the EchoMimic_v3 API
        cmd = [
            sys.executable, "inference.py",
            "--video", str(video_path),
            "--audio", str(audio_path),
            "--output", str(output_path),
            "--device", self.device,
        ]

        print(f"Running EchoMimic_v3 lip-sync...")
        print(f"Video: {video_path}")
        print(f"Audio: {audio_path}")
        print(f"Output: {output_path}")

        try:
            subprocess.run(cmd, check=True, cwd=self.echomimic_path)
            print(f"Lip-sync complete: {output_path}")
            return output_path
        except subprocess.CalledProcessError as e:
            print(f"EchoMimic_v3 failed: {e}")
            # Fallback to Wav2Lip if available
            return self._fallback_wav2lip(video_path, audio_path, output_path)

    def _fallback_wav2lip(
        self,
        video_path: Path,
        audio_path: Path,
        output_path: Path,
    ) -> Path:
        """Fallback to Wav2Lip if EchoMimic_v3 fails."""
        wav2lip_dir = ROOT / "lipsync/Wav2Lip"
        checkpoint = wav2lip_dir / "checkpoints/wav2lip_gan.pth"

        if not checkpoint.exists():
            raise RuntimeError("Neither EchoMimic_v3 nor Wav2Lip checkpoints available")

        print("Falling back to Wav2Lip...")

        # Ensure ffmpeg is in PATH for Wav2Lip
        env = os.environ.copy()
        ffmpeg_bin = ROOT / "bin"
        if ffmpeg_bin.exists():
            env["PATH"] = f"{ffmpeg_bin}:{env.get('PATH', '')}"

        cmd = [
            sys.executable, "inference.py",
            "--checkpoint_path", str(checkpoint),
            "--face", str(video_path),
            "--audio", str(audio_path),
            "--outfile", str(output_path),
            "--pads", "0", "20", "0", "0",
            "--resize_factor", "1",
            "--nosmooth",
        ]

        subprocess.run(cmd, check=True, cwd=wav2lip_dir, env=env)
        print(f"Wav2Lip lip-sync complete: {output_path}")
        return output_path


class VideoRenderer:
    """Renders final video with captions, effects, etc. using existing render_video.py"""

    def __init__(self):
        self.render_script = ROOT / "scripts/render_video.py"

    def render_with_plan(
        self,
        lip_synced_video: Path,
        text: str,
        output_path: Path,
        plan_template: Optional[Path] = None,
    ) -> Path:
        """
        Render final video using the existing render_video.py with a plan.

        Args:
            lip_synced_video: Path to lip-synced video
            text: Text for captions
            output_path: Final output path
            plan_template: Optional custom plan template

        Returns:
            Path to final rendered video
        """
        if plan_template and plan_template.exists():
            plan = json.loads(plan_template.read_text())
        else:
            # Create a default plan
            plan = self._create_default_plan(lip_synced_video, text, output_path)

        # Write plan to temp file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(plan, f)
            plan_file = Path(f.name)

        try:
            cmd = [sys.executable, str(self.render_script), str(plan_file)]
            subprocess.run(cmd, check=True, cwd=ROOT)
            print(f"Final video rendered: {output_path}")
            return output_path
        finally:
            plan_file.unlink(missing_ok=True)

    def _create_default_plan(
        self,
        video_path: Path,
        text: str,
        output_path: Path,
    ) -> dict:
        """Create a default video plan."""
        # Get video duration using ffprobe
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
                capture_output=True, text=True, check=True
            )
            duration = float(result.stdout.strip())
        except:
            duration = 10.0  # default

        return {
            "width": 1280,
            "height": 720,
            "fps": 30,
            "scenes": [
                {
                    "video": str(video_path.relative_to(ROOT)),
                    "duration": duration,
                    "text": text,
                    "transform": {
                        "zoom": 1.03,
                        "fade_in": 0.5,
                        "fade_out": 0.5,
                        "text_position": "lower_third",
                        "text_size": 36,
                        "text_color": "white",
                        "text_bg_opacity": 0.5,
                    }
                }
            ],
            "output": str(output_path.relative_to(ROOT)),
            "font_file": "/System/Library/Fonts/Geneva.ttf",
        }


class AIVideoGenerator:
    """Main orchestrator for the AI video generation pipeline."""

    def __init__(
        self,
        device: str = "cpu",
        avatar_video: Optional[Path] = None,
        voice_sample: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ):
        self.device = device
        self.avatar_video = avatar_video or DEFAULT_AVATAR
        self.voice_sample = voice_sample or DEFAULT_VOICE_SAMPLE
        self.output_dir = output_dir or DEFAULT_OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize components
        self.voice_cloner = VoiceCloner(device)
        self.lip_sync = EchoMimicLipSync(device)
        self.video_renderer = VideoRenderer()

    def generate(
        self,
        text: str,
        output_name: Optional[str] = None,
        language: str = "en",
        use_echomimic: bool = True,
        render_final: bool = True,
    ) -> Path:
        """
        Generate a complete lip-synced video from text.

        Args:
            text: Text for the avatar to speak
            output_name: Base name for output files (without extension)
            language: Language code for TTS
            use_echomimic: Whether to use EchoMimic_v3 (falls back to Wav2Lip)
            render_final: Whether to render final video with captions

        Returns:
            Path to final video
        """
        if not output_name:
            import datetime
            output_name = f"ai_video_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # Paths for intermediate files
        cloned_audio = self.output_dir / f"{output_name}_cloned.wav"
        lip_synced_video = self.output_dir / f"{output_name}_lipsynced.mp4"
        final_video = self.output_dir / f"{output_name}_final.mp4"

        print("=" * 60)
        print("AI VIDEO GENERATION PIPELINE")
        print("=" * 60)
        print(f"Input text: {text}")
        print(f"Avatar video: {self.avatar_video}")
        print(f"Voice sample: {self.voice_sample}")
        print(f"Output: {final_video}")
        print("=" * 60)

        # Step 1: Clone voice and generate speech
        print("\n[1/3] Generating cloned voice...")
        self.voice_cloner.clone_voice(
            text=text,
            speaker_wav=self.voice_sample,
            output_path=cloned_audio,
            language=language,
        )

        # Step 2: Lip-sync
        print("\n[2/3] Applying lip-sync...")
        if use_echomimic and self.lip_sync.is_available():
            self.lip_sync.run_lipsync(
                video_path=self.avatar_video,
                audio_path=cloned_audio,
                output_path=lip_synced_video,
            )
        else:
            self.lip_sync._fallback_wav2lip(
                video_path=self.avatar_video,
                audio_path=cloned_audio,
                output_path=lip_synced_video,
            )

        # Step 3: Render final video (optional)
        if render_final:
            print("\n[3/3] Rendering final video with captions...")
            self.video_renderer.render_with_plan(
                lip_synced_video=lip_synced_video,
                text=text,
                output_path=final_video,
            )
            result = final_video
        else:
            result = lip_synced_video

        print("\n" + "=" * 60)
        print("GENERATION COMPLETE!")
        print(f"Final video: {result}")
        print("=" * 60)

        return result


def main():
    parser = argparse.ArgumentParser(
        description="Generate lip-synced videos with your cloned voice",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  python generate_video.py --text "Hello, this is my AI clone speaking!"

  # With custom output name
  python generate_video.py --text "Welcome to my channel" --output my_intro

  # Use Hindi
  python generate_video.py --text "नमस्ते, मैं आपका AI क्लोन हूँ" --language hi

  # Use Wav2Lip instead of EchoMimic_v3
  python generate_video.py --text "Test" --no-echomimic

  # Skip final rendering (just get lip-synced video)
  python generate_video.py --text "Test" --no-render
        """
    )
    parser.add_argument("--text", required=True, help="Text for the avatar to speak")
    parser.add_argument("--output", help="Base name for output files")
    parser.add_argument("--language", default="en", help="Language code (en, hi, etc.)")
    parser.add_argument("--avatar", type=Path, help="Path to avatar video")
    parser.add_argument("--voice", type=Path, help="Path to voice sample")
    parser.add_argument("--output-dir", type=Path, help="Output directory")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda", "mps"], help="Device to use")
    parser.add_argument("--no-echomimic", action="store_true", help="Use Wav2Lip instead of EchoMimic_v3")
    parser.add_argument("--no-render", action="store_true", help="Skip final video rendering")

    args = parser.parse_args()

    # Validate inputs
    avatar = args.avatar or DEFAULT_AVATAR
    voice = args.voice or DEFAULT_VOICE_SAMPLE

    if not avatar.exists():
        print(f"Error: Avatar video not found: {avatar}")
        print("Please provide --avatar path or ensure output/avatar.mov exists")
        return 1

    if not voice.exists():
        print(f"Error: Voice sample not found: {voice}")
        print("Please provide --voice path or ensure output/myvoice.wav exists")
        return 1

    # Create generator and run
    generator = AIVideoGenerator(
        device=args.device,
        avatar_video=avatar,
        voice_sample=voice,
        output_dir=args.output_dir,
    )

    try:
        result = generator.generate(
            text=args.text,
            output_name=args.output,
            language=args.language,
            use_echomimic=not args.no_echomimic,
            render_final=not args.no_render,
        )
        print(f"\nSuccess! Video saved to: {result}")
        return 0
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())