# download_and_gloccy.py

Download Instagram Reels, YouTube Shorts, TikTok videos and apply glossy/gloccy video effects.

## Installation

```bash
pip install yt-dlp
# ffmpeg required (installed via homebrew: brew install ffmpeg)
```

## Quick Start

```bash
# Download and apply default glossy effect
python3 scripts/download_and_gloccy.py "https://www.instagram.com/reel/ABC123"

# Use cinematic preset
python3 scripts/download_and_gloccy.py "https://youtube.com/shorts/XYZ789" --preset cinematic

# Custom output, 10 seconds, keep audio
python3 scripts/download_and_gloccy.py "URL" --out assets/videos/my_reel.mp4 --seconds 10 --keep-audio

# Batch process multiple URLs
python3 scripts/download_and_gloccy.py "URL1" "URL2" "URL3" --batch
```

## Supported Platforms

| Platform | URL Patterns |
|----------|--------------|
| Instagram Reels | `instagram.com/reel/...`, `instagram.com/p/...` |
| YouTube Shorts | `youtube.com/shorts/...`, `youtu.be/...` |
| YouTube | `youtube.com/watch?v=...` |
| TikTok | `tiktok.com/...`, `vm.tiktok.com/...` |
| Direct Video | `.mp4`, `.mov`, `.webm` URLs |

## Presets

| Preset | Description | Best For |
|--------|-------------|----------|
| `glossy` | High contrast, saturated, vignette, sharpen | Modern social media |
| `cinematic` | Teal-orange, film grain, letterbox | Storytelling, films |
| `vibrant` | Boosted saturation, warm tones, glow | Travel, lifestyle |
| `cool` | Blue tones, high contrast, crisp | Tech, sports |
| `vintage` | Sepia, film grain, faded | Nostalgia, memories |
| `neon` | Cyberpunk colors, glowing edges | Nightlife, gaming |

```bash
# List all presets
python3 scripts/download_and_gloccy.py --list-presets
```

## Options

| Option | Description | Default |
|--------|-------------|---------|
| `--preset` | Effect preset | `glossy` |
| `--seconds` | Trim length (0 = full) | `5.0` |
| `--width` | Output width | `1080` |
| `--height` | Output height | `1920` |
| `--keep-audio` | Keep original audio | `false` |
| `--start-time` | Start offset (seconds) | `0` |
| `--cookies-from-browser` | Browser for auth | - |
| `--cookies-file` | Path to cookies.txt | - |
| `--out` | Single output path | `assets/videos/gloccy_<hash>.mp4` |
| `--out-dir` | Batch output directory | `assets/videos/gloccy` |
| `--batch` | Process multiple URLs | `false` |

## Authentication

For private/age-restricted content:

```bash
# Use browser cookies
python3 scripts/download_and_gloccy.py "URL" --cookies-from-browser chrome

# Or cookies file
python3 scripts/download_and_gloccy.py "URL" --cookies-file cookies.txt
```

## Integration with render_video.py

Output videos work directly in scene plans:

```json
{
  "scenes": [
    {
      "video": "assets/videos/gloccy_a1b2c3d4.mp4",
      "duration": 5,
      "text": "Amazing reel!",
      "transform": { "text_position": "lower_third" }
    }
  ]
}
```

## Examples

```bash
# Instagram Reel with vintage look
python3 scripts/download_and_gloccy.py "https://instagram.com/reel/ABC123" --preset vintage --seconds 8

# YouTube Shorts, keep audio, custom size
python3 scripts/download_and_gloccy.py "https://www.youtube.com/shorts/5dxgzjFwrWA?feature=share" --preset neon --keep-audio --width 720 --height 1280 --seconds 0

python3 scripts/download_and_gloccy.py "https://www.youtube.com/shorts/ekaPLT4qn2E?feature=share" --preset cinematic --keep-audio --width 720 --height 1280 --seconds 0

python3 scripts/download_and_gloccy.py "https://www.instagram.com/reel/DgUSUs3I1nZ/?utm_source=ig_web_copy_link&jplx=NTc4MTIwNjQ2YQ==" --preset cool --keep-audio --width 720 --height 1280 --seconds 0

python3 scripts/download_and_gloccy.py "https://www.youtube.com/shorts/QWPygSnlF4U?feature=share" --preset glossy --keep-audio --width 720 --height 1280 --seconds 0

python3 scripts/download_and_gloccy.py "https://www.youtube.com/shorts/QWPygSnlF4U?feature=share"  --keep-audio --width 720 --height 1280 --seconds 0
# Batch download 5 reels with cinematic preset
python3 scripts/download_and_gloccy.py \
  "https://instagram.com/reel/1" \
  "https://instagram.com/reel/2" \
  "https://youtube.com/shorts/3" \
  "https://tiktok.com/@user/video/4" \
  "https://instagram.com/reel/5" \
  --batch --preset cinematic --out-dir assets/videos/cinematic_reels
```

## Technical Details

- Uses `yt-dlp` for social media downloads (supports 1000+ sites)
- Uses `ffmpeg` for video processing with filter chains
- Auto-crops to 9:16 aspect ratio (1080x1920)
- Outputs H.264 MP4, 30fps, CRF 18 (high quality)
- Temporary files cleaned up automatically

## Requirements

- Python 3.8+
- ffmpeg (in PATH or `bin/ffmpeg`)
- yt-dlp (`pip install yt-dlp`)