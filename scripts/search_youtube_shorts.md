# search_youtube_shorts.py

Search YouTube Shorts by keyword and download top N relevant shorts for Reels/TikTok.

## Command

```bash
python3 scripts/search_youtube_shorts.py <keyword_or_plan> [options]
```

## Features

- Searches YouTube Shorts using yt-dlp (no API key required)
- Filters for actual Shorts (duration ≤ 90s), sorted by shortest first
- Downloads max 3 videos (1 per keyword from plan)
- Splits each video into 5-second segments
- Crops to vertical 1080x1920, mutes audio
- Works with plan JSON files (like `plans/reel.json`) to extract keywords from scenes
- Fallback keywords for cricket content
- Saves to `assets/videos/<slug>/scene-NN.mp4`
- Updates plan with `--apply` to add video paths to scenes
- Cookie support for YouTube bot detection

## Installation

```bash
pip install yt-dlp requests
```

Requires ffmpeg (available in `bin/ffmpeg` or system PATH).

## Usage

### From plan JSON (recommended)

```bash
python3 scripts/search_youtube_shorts.py plans/reel.json --plan --cookies-from-browser chrome --apply
```

### Direct keyword search

```bash
python3 scripts/search_youtube_shorts.py "cricket six" --cookies-from-browser chrome
```

## Options

| Option | Default | Description |
|--------|---------|-------------|
| `keyword_or_plan` | - | Search keyword OR path to plan JSON |
| `--plan` | - | Treat first argument as plan JSON path |
| `--max-results` | 1 | Videos per keyword |
| `--seconds` | 15 | Clip length per video |
| `--segment-seconds` | 5 | Segment length |
| `--max-keywords` | 3 | Keywords from plan |
| `--width` / `--height` | 1080x1920 | Target resolution |
| `--out-dir` | - | Custom output directory |
| `--apply` | - | Update plan with video paths |
| `--cookies-from-browser` | - | Browser for cookies (chrome, firefox, safari, edge) |
| `--cookies-file` | - | Path to cookies.txt |

## Default Behavior (from plan)

- Extracts **3 keywords** from first 3 scenes
- Downloads **1 video per keyword** (3 videos total)
- Each video: **15 seconds** split into **3 segments of 5 seconds**
- Total: **9 segments** (scene-01.mp4 to scene-09.mp4)
- Segments assigned to scenes 1-3 (first keyword → scene 1, etc.)

## Plan Integration

Keywords extracted from scenes (priority):
1. `scene.video_query`
2. `scene.image_query`  
3. `scene.text` (first 50 chars)
4. Fallback: `plan.topic.title`

Cricket fallback terms: "cricket six", "cricket highlights", "cricket shots", "t20 cricket", "cricket celebration"

## Cookie Support

```bash
# Extract cookies from Chrome
python3 scripts/search_youtube_shorts.py plans/reel.json --plan --cookies-from-browser chrome --apply

# Or use cookies file
python3 scripts/search_youtube_shorts.py plans/reel.json --plan --cookies-file /path/to/cookies.txt --apply
```

## Output

Downloads to `assets/videos/<slug>/scene-NN.mp4` (slug from plan topic title).

With `--apply`, updates plan:
```json
"video": "assets/videos/slug/scene-01.mp4",
"transform": { "fit": "cover" }
```

## Examples

```bash
# From plan with defaults (3 keywords, 15s clips, 5s segments)
python3 scripts/search_youtube_shorts.py plans/reel.json --plan --cookies-from-browser chrome --apply

# Custom: 2 keywords, 20s clips, 10s segments
python3 scripts/search_youtube_shorts.py plans/reel.json --plan --max-keywords 2 --seconds 20 --segment-seconds 10 --cookies-from-browser chrome --apply

# Direct search
python3 scripts/search_youtube_shorts.py "cricket six" --max-results 2 --seconds 10 --segment-seconds 5 --cookies-from-browser chrome
```