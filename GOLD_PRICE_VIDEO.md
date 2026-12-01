# Indian Gold Price Video Generator

Automated system to fetch live Indian gold/silver/commodity prices and generate Reels/Shorts videos with fancy motion effects and per-scene voice synchronization.

## Features

- **Live Price Fetching**: Scrapes gold (24K/22K/18K), silver, copper (MCX), crude WTI from Indian sources
- **Voice-Driven Timeline**: Each scene has its own `voice_text`, duration auto-calculated from TTS
- **Fancy Motion Effects**: Ken Burns zoom/pan, blur background, color grading, themed text colors
- **No Image Download**: Uses existing local images from `assets/backgrounds/indian-gold-price-today/`
- **Edge TTS**: Fast, natural-sounding Indian English voice (en-IN-PrabhatNeural)
- **Transitions**: Fade, slideleft, slideup, slideright between scenes

## Quick Start

Create an isolated environment once, then use its Python for both the generator and its renderer:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install edge-tts requests "Pillow>=10.1"
```

```bash
# Generate plan only (fast, no rendering)
.venv/bin/python scripts/generate_gold_price_video.py --skip-fetch --plan-only

# Full pipeline: fetch live prices + render video
.venv/bin/python scripts/generate_gold_price_video.py --render

# Use defaults (no live fetch)
.venv/bin/python scripts/generate_gold_price_video.py --skip-fetch --render

# Render existing plan directly
.venv/bin/python scripts/render_video.py plans/indian-gold-price-live.json
```

## Output

- **Video**: `output/reels/indian-gold-price-reel.mp4` (1080x1920, ~45-55s)
- **Plan**: `plans/indian-gold-price-live.json` (filled with live prices)

## Architecture

### Scripts

| Script | Purpose |
|--------|---------|
| `scripts/generate_gold_price_video.py` | Fetch prices, build plan with per-scene voice_text |
| `scripts/render_video.py` | Render video from plan (supports `sync_mode: per_scene`) |

### Plan Schema (per_scene mode)

```json
{
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "sync_mode": "per_scene",
  "voice_engine": "edge",
  "voice": "en-IN-PrabhatNeural",
  "voice_rate": "+0%",
  "show_subtitles": false,
  "scenes": [
    {
      "color": "#0d1117",
      "text": "GOLD & COMMODITY PRICES TODAY",
      "voice_text": "Today's gold and commodity prices in India.",
      "transform": { "ken_burns": {...}, "blur_background": true, ... }
    },
    {
      "color": "#1a1a2e",
      "text": "24K Gold: ₹1,25,230 / 10g",
      "voice_text": "Gold 24 Karat at one lakh twenty five thousand two hundred thirty rupees per ten grams.",
      "transform": { ... }
    }
  ],
  "transitions": [{"type": "fade", "duration": 0.5}, ...],
  "output": "output/reels/indian-gold-price-reel.mp4"
}
```

### Voice-Driven Timeline (sync_mode: per_scene)

1. **TTS Generation**: `edge_tts` called per scene → `scene-001-voice.mp3`, `scene-002-voice.mp3`, etc.
2. **Duration Measurement**: `ffprobe` reads each audio file duration
3. **Scene Duration Update**: `scene["duration"] = tts_duration`
4. **Video Render**: Each scene video rendered to match its voice duration
5. **Audio Concatenation**: FFmpeg `concat` filter joins all scene audio seamlessly

**Benefits:**
- Perfect lip-sync for future avatar integration
- Edit single scene's voice without re-rendering all
- Natural pauses between topics
- Voice matches visual exactly

## Price Sources

| Commodity | Source | Method |
|-----------|--------|--------|
| Gold 24K/22K/18K | goodreturns.in | HTML scrape |
| Silver (per kg) | goodreturns.in | HTML scrape |
| Copper (MCX) | moneycontrol.com / investing.com | HTML scrape |
| Crude WTI | moneycontrol.com / investing.com | HTML scrape |

## Customization

### Change Voice
```json
"voice": "en-IN-NeerjaNeural",  // Female
"voice_rate": "-10%"            // Slower
```

### Add Background Music
```json
"music": "assets/music/background.mp3",
"music_volume": 0.1,
"music_loop": true
```

### Modify Transitions
```json
"transitions": [
  {"type": "fade", "duration": 0.5},
  {"type": "slideleft", "duration": 0.5},
  {"type": "circlecrop", "duration": 0.5}
]
```

### Color Grading
```json
"color_grade": {
  "contrast": 1.1,
  "saturation": 1.15,
  "brightness": 0.02,
  "gamma": 1.0
}
```

## Adding Local Images

Place images in `assets/backgrounds/indian-gold-price-today/`:
```
scene-01-1.png  (intro)
scene-02-1.webp (24K gold)
scene-03-1.jpg  (22K gold)
scene-04-1.webp (18K gold)
scene-05-1.webp (silver)
scene-06-1.jpg  (copper)
scene-07-1.jpg  (crude)
scene-08-1.webp (outro)
```

Images auto-detected by scene number. Falls back to solid color backgrounds if missing.

## Requirements

- Python 3.10+
- FFmpeg (with libx264; `drawtext` is optional when Pillow is installed, but if present FFmpeg must include libfreetype)
- Pillow 10.1+ (caption fallback for FFmpeg builds without `drawtext`)
- edge-tts and requests: install into the same virtual environment used to render (see Quick Start).

## File Structure

```
AIVideos/
├── scripts/
│   ├── generate_gold_price_video.py   # Main generator
│   └── render_video.py                # Video renderer
├── plans/
│   ├── indian-gold-price-live.json    # Generated plan
│   └── indian-gold-price-template.json # Template (optional)
├── assets/
│   └── backgrounds/
│       └── indian-gold-price-today/   # Scene images
├── output/
│   └── reels/
│       └── indian-gold-price-reel.mp4 # Final video
└── GOLD_PRICE_VIDEO.md                # This file
```

## Troubleshooting

**Text not rendering**: Ensure no emojis in `text` field (Geneva font doesn't support them)

**Voice cut off**: Use `"extend_last_scene": true` in plan (holds last frame until audio ends)

**Font errors on Linux**: Install `fonts-dejavu-core` or set `font_file` in transform

**Slow rendering**: Reduce `encoding_preset` to "fast" or "veryfast", increase `crf` to 23

## Automation

Run daily via cron:
```bash
0 9 * * * cd /path/to/AIVideos && python3 scripts/generate_gold_price_video.py --render >> logs/gold_price.log 2>&1
```

Or GitHub Actions for cloud rendering.