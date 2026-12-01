#!/usr/bin/env python3
"""
Setup script for EchoMimic_v3 lip-sync model.

This script:
1. Clones the EchoMimic_v3 repository
2. Installs dependencies
3. Downloads model checkpoints
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ECHOMIMIC_DIR = ROOT / "lipsync/EchoMimic_v3"


def run_cmd(cmd: list[str], cwd: Path = None, check: bool = True) -> bool:
    """Run a command and return success status."""
    print(f"+ {' '.join(cmd)}")
    try:
        subprocess.run(cmd, check=check, cwd=cwd)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Command failed: {e}")
        return False


def main():
    print("=" * 60)
    print("EchoMimic_v3 Setup")
    print("=" * 60)

    # 1. Clone repository
    if ECHOMIMIC_DIR.exists():
        print(f"EchoMimic_v3 already exists at {ECHOMIMIC_DIR}")
        response = input("Re-clone? (y/N): ").strip().lower()
        if response == 'y':
            import shutil
            shutil.rmtree(ECHOMIMIC_DIR)
        else:
            print("Skipping clone.")
    else:
        print("\n[1/4] Cloning EchoMimic_v3 repository...")
        if not run_cmd([
            "git", "clone", "https://github.com/antgroup/EchoMimic_v3.git",
            str(ECHOMIMIC_DIR)
        ], cwd=ROOT):
            return 1

    # 2. Install dependencies
    print("\n[2/4] Installing Python dependencies...")
    req_file = ECHOMIMIC_DIR / "requirements.txt"
    if req_file.exists():
        if not run_cmd([sys.executable, "-m", "pip", "install", "-r", str(req_file)], cwd=ECHOMIMIC_DIR):
            return 1
    else:
        print("No requirements.txt found in EchoMimic_v3, installing common deps...")
        run_cmd([sys.executable, "-m", "pip", "install", "einops", "omegaconf", "hydra-core", "accelerate"])

    # 3. Download checkpoints
    print("\n[3/4] Setting up checkpoints directory...")
    checkpoints_dir = ECHOMIMIC_DIR / "checkpoints"
    checkpoints_dir.mkdir(parents=True, exist_ok=True)

    print("\n[4/4] Downloading model checkpoints...")
    print("EchoMimic_v3 checkpoints need to be downloaded from:")
    print("  - Hugging Face: https://huggingface.co/antgroup/EchoMimic_v3")
    print("  - Or GitHub Releases: https://github.com/antgroup/EchoMimic_v3/releases")
    print("")
    print("Required files (place in lipsync/EchoMimic_v3/checkpoints/):")
    print("  - denoising_unet.pth")
    print("  - reference_unet.pth")
    print("  - motion_module.pth")
    print("  - face_encoder.pth")
    print("  - audio_encoder.pth")
    print("")

    # Check if checkpoints exist
    required_checkpoints = [
        "denoising_unet.pth",
        "reference_unet.pth",
        "motion_module.pth",
        "face_encoder.pth",
        "audio_encoder.pth",
    ]

    missing = []
    for cp in required_checkpoints:
        if not (checkpoints_dir / cp).exists():
            missing.append(cp)

    if missing:
        print(f"Missing checkpoints: {', '.join(missing)}")
        print("Please download them manually and place in:", checkpoints_dir)
    else:
        print("All checkpoints found!")

    print("\n" + "=" * 60)
    print("Setup complete!")
    print("=" * 60)
    print("To test EchoMimic_v3:")
    print(f"  cd {ECHOMIMIC_DIR}")
    print("  python inference.py --help")
    print("")
    print("Then use the main generator:")
    print("  python generate_video.py --text \"Hello world!\"")

    return 0


if __name__ == "__main__":
    sys.exit(main())