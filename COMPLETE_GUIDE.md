# AI Video Generator - Complete Setup & Usage Guide

Generate videos of your digital avatar speaking any text with your cloned voice and perfect lip-sync.

## Prerequisites

- Python 3.10+
- FFmpeg installed and in PATH
- Your avatar video (`output/avatar.mov`)
- Your voice sample (`output/myvoice.wav` - 10-30 seconds of clear speech)

---

## Step 1: Install Dependencies

```bash
cd /Users/raghav/Projects/AIVideos

# Install Python packages
python -m pip install -r requirements.txt
```

**requirements.txt contents:**
```
torch==2.2.2
torchvision==0.17.2
torchaudio==2.2.2
TTS==0.22.0
librosa
soundfile
pydub
opencv-contrib-python
ffmpeg-python
numpy
tqdm
numba
requests
huggingface-hub
accelerate
transformers==4.36.0
safetensors
einops
omegaconf
hydra-core
```

---

## Step 2: Prepare Your Assets

### Avatar Video
- A video of you speaking (face clearly visible, front-facing)
- Recommended: 10-30 seconds, 720p or 1080p
- Place at: `output/avatar.mov`

```bash
# If you have a different format, convert:
ffmpeg -i your_avatar.mp4 -c:v libx264 -crf 18 output/avatar.mov
```

### Voice Sample
- 10-30 seconds of your clear speech (no background noise)
- Format: WAV, 16kHz, mono
- Place at: `output/myvoice.wav`

```bash
# Convert from m4a/mp3 if needed:
ffmpeg -i your_voice.m4a -ac 1 -ar 16000 output/myvoice.wav

# Verify:
ffprobe output/myvoice.wav
# Should show: 16000 Hz, mono, s16
```

---

## Step 3: Choose Lip-Sync Engine

### Option A: Wav2Lip (Ready to Use - No Extra Setup)

Already configured in this project. Uses the local `lipsync/Wav2Lip/` directory.

**Pros:** Works immediately, no downloads needed  
**Cons:** Lower quality, slower on CPU

### Option B: EchoMimic_v3 (Best Quality - Requires Setup)

State-of-the-art lip-sync from AntGroup.

```bash
# Run setup script
python setup_echomimic.py
```

**Then manually download checkpoints** from:
- https://huggingface.co/antgroup/EchoMimic_v3
- Place in: `lipsync/EchoMimic_v3/checkpoints/`

Required files:
- `denoising_unet.pth`
- `reference_unet.pth`
- `motion_module.pth`
- `face_encoder.pth`
- `audio_encoder.pth`

**Pros:** Much better quality, more natural mouth movements  
**Cons:** Requires manual checkpoint download, more VRAM

---

## Step 4: Accept Coqui TTS License

XTTS v2 requires accepting the CPML license. Set this environment variable:

```bash
# For current session:
export COQUI_TOS_AGREED=1

# Or prefix each command:
COQUI_TOS_AGREED=1 python generate_video.py ...
```

---

## Step 5: Generate Your First Video

### Basic Usage (Wav2Lip - works immediately)

```bash
COQUI_TOS_AGREED=1 python generate_video.py \
  --text "Hello! This is my AI clone speaking with my cloned voice." \
  --output my_first_video \
  --no-echomimic
```

### With EchoMimic_v3 (after setup)

```bash
COQUI_TOS_AGREED=1 python generate_video.py \
  --text "Hello! This uses EchoMimic_v3 for better lip-sync." \
  --output echomimic_video
```

### Hindi Example

```bash
COQUI_TOS_AGREED=1 python generate_video.py \
  --text "नमस्ते! मैं आपका AI क्लोन हूँ। मैं हिंदी में बोल सकता हूँ।" \
  --language hi \
  --output hindi_video
```

### Custom Avatar/Voice Files

```bash
COQUI_TOS_AGREED=1 python generate_video.py \
  --text "Using custom files." \
  --avatar path/to/your/avatar.mp4 \
  --voice path/to/your/voice.wav \
  --output custom_files
```

### Skip Final Rendering (Lip-Sync Only)

```bash
COQUI_TOS_AGREED=1 python generate_video.py \
  --text "Raw lip-synced video without captions." \
  --no-render \
  --output lipsync_only
```

---

## Step 6: Find Your Output

All outputs go to `output/`:

```
output/
├── my_first_video_cloned.wav      # Cloned voice audio
├── my_first_video_lipsynced.mp4   # Lip-synced video (intermediate)
└── my_first_video_final.mp4       # Final video with captions/effects
```

---

## Command Reference

```
generate_video.py --text TEXT [options]

Required:
  --text TEXT              Text for avatar to speak

Optional:
  --output NAME            Base name for output files (default: timestamp)
  --language CODE          Language: en, hi, es, fr, de, pt, pl, tr, ru, nl, cs, ar, zh, ja, hu, ko (default: en)
  --avatar PATH            Avatar video path (default: output/avatar.mov)
  --voice PATH             Voice sample path (default: output/myvoice.wav)
  --output-dir PATH        Output directory (default: output/)
  --device DEVICE          Device: cpu, cuda, mps (default: cpu)
  --no-echomimic           Use Wav2Lip instead of EchoMimic_v3
  --no-render              Skip final rendering (lip-sync only)
```

---

## Run Examples

```bash
python examples.py
```

Shows interactive menu with 7 examples:
1. Basic English
2. Hindi Video
3. Custom Output Name
4. Use Wav2Lip (Fallback)
5. Skip Final Render
6. Custom Avatar & Voice
7. Long Text

---

## Pipeline Stages

| Stage | Input | Output | Time (CPU) |
|-------|-------|--------|------------|
| 1. Voice Clone | text + voice sample | `*_cloned.wav` | ~10-30s |
| 2. Lip Sync | avatar video + audio | `*_lipsynced.mp4` | ~2-10 min |
| 3. Final Render | lip-synced video + text | `*_final.mp4` | ~10-30s |

---

## Troubleshooting

### "Avatar video not found"
```bash
# Ensure file exists
ls -la output/avatar.mov

# Or provide custom path
--avatar /path/to/your/video.mp4
```

### "Voice sample not found"
```bash
# Ensure file exists
ls -la output/myvoice.wav

# Convert if needed
ffmpeg -i input.m4a -ac 1 -ar 16000 output/myvoice.wav
```

### "COQUI_TOS_AGREED" error
```bash
export COQUI_TOS_AGREED=1
# Or prefix command:
COQUI_TOS_AGREED=1 python generate_video.py ...
```

### Out of Memory / Slow Processing
```bash
# Reduce avatar resolution before lip-sync
ffmpeg -i output/avatar.mov -vf scale=640:-2 output/avatar_small.mov
# Then use:
--avatar output/avatar_small.mov
```

### CUDA/MPS Issues
```bash
# Force CPU mode
--device cpu
```

### Transformers Import Error
```bash
# Ensure correct version
pip install transformers==4.36.0
```

### EchoMimic_v3 Not Working
The system automatically falls back to Wav2Lip. To force Wav2Lip:
```bash
--no-echomimic
```

---

## Project Structure

```
AIVideos/
├── generate_video.py          # Main application
├── setup_echomimic.py         # EchoMimic_v3 setup
├── examples.py                # Usage examples
├── requirements.txt           # Python dependencies
├── README_AI_VIDEO.md         # This file
├── LIPSYNC_SETUP.md           # Wav2Lip detailed setup
├── output/
│   ├── avatar.mov             # Your avatar video
│   ├── myvoice.wav            # Your voice sample
│   └── *_final.mp4            # Generated videos
├── lipsync/
│   ├── Wav2Lip/               # Wav2Lip (fallback, ready)
│   └── EchoMimic_v3/          # EchoMimic_v3 (primary, needs setup)
├── scripts/
│   ├── render_video.py        # Final video renderer
│   └── text_to_voice.py       # Edge TTS (alternative)
└── plans/                     # Video plan templates
```

---

## Performance Tips

1. **Use GPU** if available: `--device cuda` (NVIDIA) or `--device mps` (Apple Silicon)
2. **Lower resolution** for faster lip-sync: scale avatar to 640px width
3. **Shorter text** = faster generation
4. **Wav2Lip** is faster than EchoMimic_v3 on CPU

---

## License Notes

- **XTTS v2**: Coqui CPML (non-commercial) / Commercial license from Coqui
- **EchoMimic_v3**: Apache 2.0 / Check original repo
- **Wav2Lip**: Personal/research use only
- **Your content**: You own your generated videos

---

## Support

- **Wav2Lip details**: See `LIPSYNC_SETUP.md`
- **EchoMimic_v3 issues**: https://github.com/antgroup/EchoMimic_v3
- **Coqui TTS**: https://github.com/coqui-ai/TTS