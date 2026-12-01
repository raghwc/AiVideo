# AI Video Generator - Voice Cloning + Lip Sync

Generate videos of your digital avatar speaking any text with your cloned voice and perfect lip-sync.

## Features

- **Voice Cloning**: Uses Coqui TTS XTTS v2 to clone your voice from a short sample
- **Lip Sync**: Supports EchoMimic_v3 (state-of-the-art) with Wav2Lip fallback
- **Multi-language**: Supports English, Hindi, and 16+ other languages
- **Professional Output**: Adds captions, effects, and formatting via FFmpeg

## Quick Start

### 1. Install Dependencies

```bash
cd /Users/raghav/Projects/AIVideos
python -m pip install -r requirements.txt
```

### 2. Prepare Your Assets

You need:
- **Avatar video**: A video of you speaking (face clearly visible) → `output/avatar.mov`
- **Voice sample**: 10-30 seconds of your clear speech → `output/myvoice.wav`

The project already has these files. If you want to use your own:
```bash
# Place your files in output/
cp /path/to/your/avatar.mov output/
cp /path/to/your/voice.wav output/myvoice.wav
```

### 3. (Optional) Set Up EchoMimic_v3

For best lip-sync quality, install EchoMimic_v3:

```bash
python setup_echomimic.py
```

**Important**: You must manually download model checkpoints from:
- https://huggingface.co/antgroup/EchoMimic_v3
- Place in `lipsync/EchoMimic_v3/checkpoints/`

Required files:
- `denoising_unet.pth`
- `reference_unet.pth`
- `motion_module.pth`
- `face_encoder.pth`
- `audio_encoder.pth`

If you skip this, the system automatically falls back to Wav2Lip (already configured).

### 4. Generate Your First Video

```bash
python generate_video.py --text "Hello! This is my AI clone speaking."
```

Output: `output/ai_video_YYYYMMDD_HHMMSS_final.mp4`

## Usage Examples

### Basic English
```bash
python generate_video.py --text "Welcome to my channel! Please subscribe."
```

### Hindi
```bash
python generate_video.py --text "नमस्ते! मैं आपका AI क्लोन हूँ।" --language hi
```

### Custom Output Name
```bash
python generate_video.py --text "My custom video" --output my_video
```

### Use Wav2Lip (Faster, No Extra Setup)
```bash
python generate_video.py --text "Using Wav2Lip" --no-echomimic
```

### Only Lip-Sync (No Captions/Effects)
```bash
python generate_video.py --text "Raw lip-synced video" --no-render
```

### Custom Avatar/Voice Files
```bash
python generate_video.py --text "Custom assets" --avatar path/to/avatar.mp4 --voice path/to/voice.wav
```

### Long Text
```bash
python generate_video.py --text "Your long script here..." --output long_video
```

## Run Examples

```bash
python examples.py
```

## Command Reference

```
generate_video.py --text TEXT [options]

Required:
  --text TEXT              Text for avatar to speak

Optional:
  --output NAME            Base name for output files
  --language CODE          Language (en, hi, es, fr, de, etc.) [default: en]
  --avatar PATH            Avatar video path [default: output/avatar.mov]
  --voice PATH             Voice sample path [default: output/myvoice.wav]
  --output-dir PATH        Output directory [default: output/]
  --device DEVICE          Device: cpu, cuda, mps [default: cpu]
  --no-echomimic           Use Wav2Lip instead of EchoMimic_v3
  --no-render              Skip final rendering (lip-sync only)
```

## Pipeline Stages

1. **Voice Cloning** (XTTS v2)
   - Input: Your voice sample + text
   - Output: `output/*_cloned.wav`

2. **Lip Sync** (EchoMimic_v3 or Wav2Lip)
   - Input: Avatar video + cloned audio
   - Output: `output/*_lipsynced.mp4`

3. **Final Render** (Optional)
   - Input: Lip-synced video + text
   - Output: `output/*_final.mp4` (with captions, zoom, fades)

## Troubleshooting

### "Voice sample not found"
Ensure `output/myvoice.wav` exists. Convert from m4a if needed:
```bash
ffmpeg -i output/myvoice.m4a -ac 1 -ar 16000 output/myvoice.wav
```

### "Avatar video not found"
Ensure `output/avatar.mov` exists, or provide `--avatar` path.

### CUDA/MPS Issues
Force CPU mode:
```bash
python generate_video.py --text "Test" --device cpu
```

### EchoMimic_v3 Not Working
The system automatically falls back to Wav2Lip. To force Wav2Lip:
```bash
python generate_video.py --text "Test" --no-echomimic
```

### Memory Issues
Reduce video resolution before lip-sync:
```bash
ffmpeg -i output/avatar.mov -vf scale=640:-2 output/avatar_small.mov
# Then use --avatar output/avatar_small.mov
```

## Project Structure

```
AIVideos/
├── generate_video.py          # Main application
├── setup_echomimic.py         # EchoMimic_v3 setup
├── examples.py                # Usage examples
├── requirements.txt           # Python dependencies
├── output/
│   ├── avatar.mov             # Your avatar video
│   ├── myvoice.wav            # Your voice sample
│   └── *_final.mp4            # Generated videos
├── lipsync/
│   ├── Wav2Lip/               # Wav2Lip (fallback)
│   └── EchoMimic_v3/          # EchoMimic_v3 (primary)
├── scripts/
│   ├── render_video.py        # Final video renderer
│   └── text_to_voice.py       # Edge TTS (alternative)
└── plans/                     # Video plan templates
```

## License

- XTTS v2: Coqui TTS license (commercial use requires license)
- EchoMimic_v3: Apache 2.0 / Check original repo
- Wav2Lip: Personal/research use only (check license)
- Your content: You own your generated videos

## Support

Check the `LIPSYNC_SETUP.md` for Wav2Lip details.
For EchoMimic_v3 issues, see: https://github.com/antgroup/EchoMimic_v3