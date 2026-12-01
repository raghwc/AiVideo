# AI Video Generator - Master Documentation

**Project:** `/Users/raghav/Projects/AIVideos`  
**Last Updated:** 2026-11-21

---

## 📚 Documentation Index

| File | Purpose | Status |
|------|---------|--------|
| `README.md` | Main documentation (this file) | ✅ Current |
| `COMPLETE_GUIDE.md` | Step-by-step setup guide | ✅ Complete |
| `README_AI_VIDEO.md` | AI Video Generator specific docs | ✅ Complete |
| `LIPSYNC_SETUP.md` | Wav2Lip detailed setup | ✅ Existing |
| `plans/research-brief.md` | Research workflow docs | ✅ Existing |

---

## 🎯 Quick Start (3 Commands)

```bash
cd /Users/raghav/Projects/AIVideos

# 1. Install (one-time)
python -m pip install -r requirements.txt

# 2. Generate video (Wav2Lip - CPU ready)
COQUI_TOS_AGREED=1 python generate_video.py --text "Hello AI clone!" --output test --no-echomimic

# 3. Research topic for content
python scripts/research_topic.py --topic "GTA6" --model qwen2:1.5b
```

---

## 📁 Project Structure

```
AIVideos/
├── 📄 Main Scripts
│   ├── generate_video.py          # Text → Voice Clone → Lip-Sync → Video
│   ├── setup_echomimic.py         # EchoMimic_v3 setup
│   ├── examples.py                # Usage examples
│   └── requirements.txt           # Dependencies
│
├── 🎬 Lip-Sync Engines (lipsync/)
│   ├── Wav2Lip/                   # ✅ Ready (CPU, good quality)
│   ├── EchoMimic_v3/              # ⚠️ Needs checkpoints + GPU
│   ├── EchoMimic_v2/              # ⚠️ Needs checkpoints + GPU  
│   └── Hallo2/                    # ⚠️ Needs A100 GPU
│
├── 🔧 Processing Scripts (scripts/)
│   ├── render_video.py            # Professional FFmpeg renderer
│   ├── text_to_voice.py           # Edge TTS alternative
│   ├── fetch_backgrounds.py       # Auto web image search
│   └── research_topic.py          # Ollama topic research
│
├── 📦 Assets
│   ├── output/                    # Generated videos/audio
│   │   ├── avatar.mov             # Your avatar (PUT HERE)
│   │   ├── myvoice.wav            # Your voice (PUT HERE)
│   │   └── *_final.mp4            # Results
│   └── assets/backgrounds/auto/   # Auto-fetched backgrounds
│
├── 📋 Plans (plans/)
│   └── *.json                     # Video render plans
│
└── 📚 Documentation
    ├── README.md                  # This file
    ├── COMPLETE_GUIDE.md          # Full setup guide
    ├── README_AI_VIDEO.md         # Generator docs
    └── LIPSYNC_SETUP.md           # Wav2Lip guide
```

---

## 🎬 Core Pipeline: `generate_video.py`

### Usage
```bash
COQUI_TOS_AGREED=1 python generate_video.py [OPTIONS]

Required:
  --text TEXT              Text for avatar to speak

Optional:
  --output NAME            Output base name (default: timestamp)
  --language CODE          en, hi, es, fr, de, etc. (default: en)
  --avatar PATH            Avatar video (default: output/avatar.mov)
  --voice PATH             Voice sample (default: output/myvoice.wav)
  --device DEVICE          cpu, cuda, mps (default: cpu)
  --no-echomimic           Use Wav2Lip (works on CPU) ← RECOMMENDED
  --no-render              Skip final render (lip-sync only)
```

### Pipeline Stages
| Stage | Tool | Input | Output | Time (CPU) |
|-------|------|-------|--------|------------|
| 1. Voice Clone | XTTS v2 | text + voice sample | `*_cloned.wav` | ~10-15s |
| 2. Lip Sync | Wav2Lip | avatar + audio | `*_lipsynced.mp4` | ~1-5 min |
| 3. Final Render | FFmpeg | lip-synced + plan | `*_final.mp4` | ~10-30s |

### Examples
```bash
# Basic English
COQUI_TOS_AGREED=1 python generate_video.py --text "Welcome to my channel!" --output intro

# Hindi
COQUI_TOS_AGREED=1 python generate_video.py --text "नमस्ते! मैं AI क्लोन हूँ।" --language hi --output hindi

# Custom assets
COQUI_TOS_AGREED=1 python generate_video.py --text "Custom files" --avatar /path/video.mp4 --voice /path/voice.wav

# Lip-sync only (no captions)
COQUI_TOS_AGREED=1 python generate_video.py --text "Test" --no-render --output lipsync_only
```

---

## 🔬 Research: `research_topic.py`

### Usage
```bash
python scripts/research_topic.py --topic "YOUR_TOPIC" [OPTIONS]

Options:
  --model MODEL       Ollama model (default: llama3.2:3b)
  --output-dir DIR    Output directory (default: research_output)
  --timeout SECS      Request timeout (default: 300)
  --raw               Output JSON to stdout
  --no-save           Don't save file
```

### Recommended Models (Speed vs Quality)
| Model | Size | Speed | Quality | Install |
|-------|------|-------|---------|---------|
| `qwen2:1.5b` | 1.5B | ⚡ Fast | Good | `ollama pull qwen2:1.5b` |
| `phi3:mini` | 3.8B | ⚡ Fast | Good | `ollama pull phi3:mini` |
| `llama3.2:3b` | 3B | 🐢 Slow | Better | `ollama pull llama3.2:3b` |
| `llama3.1:8b` | 8B | 🐢🐢 Slow | Best | `ollama pull llama3.1:8b` |

### Output JSON Structure
```json
{
  "topic": "GTA6",
  "overview": {"what_is_it": "...", "why_it_matters": "..."},
  "timeline": [{"date": "2023-12-05", "event": "Trailer 1 released", "significance": "..."}],
  "facts_vs_rumors": {
    "confirmed_facts": ["Set in Vice City", "Dual protagonists Lucia/Jason"],
    "rumors_speculation": ["Release fall 2025", "Map includes Caribbean islands"]
  },
  "video_script": {
    "hook": "Rockstar just dropped the biggest news...",
    "sections": [{"title": "The Announcement", "duration_seconds": 60, "content": "..."}],
    "cta": "What do you think? Comment below!",
    "estimated_word_count": 750
  },
  "title_ideas": [
    "GTA 6 CONFIRMED: Everything We Know",
    "5 Shocking GTA 6 Details From The Trailer",
    "Is GTA 6 Coming in 2025? Release Date Analysis",
    "GTA 6 Map Leaked: Vice City + Caribbean?",
    "Why GTA 6 Will Be The Biggest Game Ever"
  ],
  "sources": [{"title": "Rockstar Newswire", "url": "https://...", "type": "official", "date": "2023-12-05", "key_points": ["Trailer release", "2025 window"]}]
}
```

### Example
```bash
# Fast research with small model
python scripts/research_topic.py --topic "GTA6 release date" --model qwen2:1.5b --raw > gta6.json

# Use in pipeline
python scripts/research_topic.py --topic "AI regulation 2024" --model phi3:mini
```

---

## 🖼️ Backgrounds: `fetch_backgrounds.py`

### Usage
```bash
python scripts/fetch_backgrounds.py --text "YOUR_SCRIPT" [OPTIONS]

Options:
  --num-images N        Number of backgrounds (default: 3)
  --create-plan         Also create video plan
  --avatar-video PATH   Avatar video for plan
  --plan-output PATH    Plan JSON output path
```

### Features
- Extracts keywords from text (removes stop words)
- Searches DuckDuckGo/Bing for "keyword professional background"
- Downloads to `assets/backgrounds/auto/`
- Creates alternating plan: background → avatar → background → avatar
- Ken Burns zoom on backgrounds, blur_background on avatar

### Example
```bash
# Fetch + create plan
python scripts/fetch_backgrounds.py \
  --text "GTA 6 confirmed for 2025 release with dual protagonists" \
  --num-images 3 \
  --create-plan \
  --avatar-video output/gta6_lipsynced.mp4 \
  --plan-output plans/gta6_bg.json

# Render
python scripts/render_video.py plans/gta6_bg.json
```

---

## 🎞️ Video Rendering: `render_video.py`

### Plan JSON Format
```json
{
  "width": 1280,
  "height": 720,
  "fps": 30,
  "scenes": [
    {
      "image": "assets/backgrounds/auto/bg_0.jpg",
      "duration": 5.0,
      "transform": {"ken_burns": {"enabled": true, "zoom_start": 1.0, "zoom_end": 1.15}}
    },
    {
      "video": "output/avatar_1280x720.mp4",
      "duration": 5.0,
      "transform": {"blur_background": true, "zoom": 1.0}
    }
  ],
  "output": "output/final_video.mp4",
  "transitions": [{"type": "fade", "duration": 0.5}]
}
```

### Transform Options
| Option | Description |
|--------|-------------|
| `ken_burns` | Slow zoom/pan on images |
| `blur_background` | Blur bg, keep subject sharp (video) |
| `zoom` | Static zoom factor |
| `fade_in/out` | Fade duration in seconds |
| `text_*` | Caption styling (position, color, size, bg) |

---

## ⚡ Lip-Sync Engine Comparison

| Engine | Quality | CPU Speed | GPU Speed | Setup Difficulty | Status |
|--------|---------|-----------|-----------|------------------|--------|
| **Wav2Lip** | Good | ~1 min/5s | ~5s/5s | ✅ Ready | **Use this** |
| **EchoMimic_v2** | Better | ❌ No | ~3s/5s | ⚠️ Checkpoints | GPU only |
| **EchoMimic_v3** | Best | ❌ No | ~2s/5s | ⚠️ Checkpoints | GPU only |
| **Hallo2** | 4K, hour+ | ❌ No | ~4hr/30min | ⚠️ Complex | A100 only |

**Recommendation:** Use `--no-echomimic` (Wav2Lip) for local CPU. For production quality, use cloud GPU with EchoMimic.

---

## 🔧 Troubleshooting

### Common Errors

| Error | Solution |
|-------|----------|
| `Avatar video not found` | `cp your_video.mov output/avatar.mov` or use `--avatar` |
| `Voice sample not found` | `ffmpeg -i in.m4a -ac 1 -ar 16000 output/myvoice.wav` |
| `COQUI_TOS_AGREED` | `export COQUI_TOS_AGREED=1` |
| `FFmpeg not found` | Fixed in code - adds `bin/` to PATH |
| `Ollama timeout` | Use smaller model (`qwen2:1.5b`) or `--timeout 600` |
| `Dimension mismatch` | Resize avatar: `ffmpeg -i in.mov -vf scale=1280:720 out.mp4` |

### Performance Tips
1. **Downscale avatar** for speed: `ffmpeg -i avatar.mov -vf scale=320:-2 avatar_small.mp4`
2. **Use GPU** if available: `--device cuda` (NVIDIA) or `--device mps` (Apple Silicon)
3. **Cache XTTS** - first run downloads ~1.9GB, subsequent runs are fast
4. **Use cloud GPU** (RunPod, Lambda) for EchoMimic/Hallo2

---

## 📋 Requirements

### System
- Python 3.10+
- FFmpeg (included in `bin/`)
- Ollama: `brew install ollama && ollama serve`

### Python Packages
```txt
torch==2.2.2
TTS==0.22.0
librosa, soundfile, pydub
opencv-contrib-python, ffmpeg-python
numpy, tqdm, transformers==4.36.0
einops, omegaconf, hydra-core
requests, beautifulsoup4, lxml
```

### Auto-Downloaded Models
| Model | Size | Purpose |
|-------|------|---------|
| XTTS v2 | ~1.9 GB | Voice cloning |
| Wav2Lip GAN | ~300 MB | Lip sync |

---

## ⚖️ License Notes

| Component | License | Commercial Use |
|-----------|---------|----------------|
| XTTS v2 | Coqui CPML | ❌ Requires license |
| Wav2Lip | Research only | ❌ Personal only |
| EchoMimic | Apache 2.0 | ✅ Check repo |
| Hallo2 | Research | ❌ Check repo |
| Your generated content | Yours | ✅ You own |

---

## 🚀 Complete Workflow Example

```bash
# 1. Research topic
python scripts/research_topic.py --topic "GTA6 trailer analysis" --model qwen2:1.5b --raw > research.json

# 2. Extract script from research (manual)
# 3. Generate lip-synced video
COQUI_TOS_AGREED=1 python generate_video.py \
  --text "Rockstar confirmed GTA 6 for 2025..." \
  --output gta6_news \
  --avatar output/avatar_1280x720.mp4 \
  --no-echomimic

# 4. Add professional backgrounds
python scripts/fetch_backgrounds.py \
  --text "GTA 6 confirmed for 2025 release with dual protagonists" \
  --num-images 3 \
  --create-plan \
  --avatar-video output/gta6_news_lipsynced.mp4 \
  --plan-output plans/gta6_final.json

python scripts/render_video.py plans/gta6_final.json

# Final output: output/gta6_final.mp4
```

---

## 📞 Support Files

- `COMPLETE_GUIDE.md` - Detailed setup with screenshots
- `README_AI_VIDEO.md` - Generator-specific documentation  
- `LIPSYNC_SETUP.md` - Wav2Lip advanced configuration
- `plans/` - Example video plans for reference
- `examples.py` - Interactive example runner

---

**End of Master Documentation**