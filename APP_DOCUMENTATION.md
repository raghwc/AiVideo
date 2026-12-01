# AI Videos Toolkit - Application Documentation

## Overview
A unified Streamlit application providing three video production tools:
1. **Scene Title Card Renderer** - Creates animated title cards for videos
2. **Video Trimmer** - Trims video clips with precise start/end points
3. **Download & Gloccy** - Downloads a video URL, applies a selected effect, and previews saved videos

## Requirements
- Python 3.10+
- FFmpeg/FFprobe (system dependency)
- Python packages from `requirements.txt`

## Installation

```bash
# Install system dependency (macOS)
brew install ffmpeg

# Or download static builds
curl -L "https://evermeet.cx/ffmpeg/ffmpeg-7.1.zip" -o /tmp/ffmpeg.zip
unzip /tmp/ffmpeg.zip -d ~/bin
chmod +x ~/bin/ffmpeg ~/bin/ffprobe
export PATH="$HOME/bin:$PATH"

# Create an isolated environment (avoids Homebrew's externally-managed Python restriction)
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies needed to run the web app and downloader
python -m pip install --upgrade pip
python -m pip install streamlit ffmpeg-python yt-dlp
```

## Running the Application

```bash
export PATH="$HOME/bin:$PATH"
python -m streamlit run app.py
```

Access at `http://localhost:8501`

If you open a new terminal, activate the environment again with
`source .venv/bin/activate`. You can also launch without activating it by
running `.venv/bin/python -m streamlit run app.py`. The full
`requirements.txt` includes additional AI-model dependencies that are not
needed for the web app.

In the **Download & Gloccy** tool, paste a video URL and select the preset,
clip length, start time, output dimensions, audio handling, and optional
authentication. Outputs are saved under `assets/videos` and shown in the video
library. FFmpeg and yt-dlp must be installed for downloading and processing.

## Project Structure

```
AIVideos/
├── app.py                      # Main application entry point
├── video_trimmer.py            # Core video trimming logic
├── video_trimmer_ui.py         # Video trimmer Streamlit UI
├── gloccy_ui.py                # Video downloader and Gloccy processing UI
├── requirements.txt            # Python dependencies
├── assets/
│   ├── videos/                 # Source videos (input)
│   └── output/                 # Trimmed videos (output)
├── video_trimmer_ui.py         # Video trimmer UI module
└── VIDEO_TRIMMER_PLAN.md       # Implementation plan
```

## Tool 1: Scene Title Card Renderer

### Features
- Real-time preview of title card with Ken Burns effect
- Configurable text, colors, fonts, animations
- Gold bullion background with canvas rendering
- Live JSON output for integration
- Aspect ratio support: 16:9, 9:16

### Controls
| Parameter | Range | Description |
|-----------|-------|-------------|
| Text | String | Title text with auto-wrap |
| Text Size | 28-96px | Font size |
| Wrap Width | 12-45 chars | Line break threshold |
| BG Opacity | 0.0-1.0 | Text background transparency |
| Blur BG | Toggle | Apply blur to background |
| Text Shadow | Toggle | Drop shadow on text |
| Ken Burns | Toggle | 1.0→1.08 zoom animation |
| Colors | Pickers | Text & background colors |

### Output
- Live JSON configuration for video generation pipeline
- Copy-to-clipboard button

## Tool 2: Video Trimmer

### Features
- Recursive video scanner (`assets/videos/**/*.mp4`)
- Native video player (`st.video`) - fits 400px width
- Visual timeline with trim region highlight
- Dual sliders for precise trim control
- Stream copy (fast) or re-encode (frame-accurate)
- Auto-named output: `{stem}_trim_{start}s-{end}s.mp4`

### Workflow
1. Select video from dropdown (shows relative path + size)
2. Adjust **Trim Start** slider (0 to duration-0.1s)
3. Adjust **Trim End** slider (0.1s to duration)
4. Choose export mode:
   - **Stream Copy** (default): Fast, keyframe-accurate
   - **Re-encode**: Frame-accurate, set CRF quality (18-28)
5. Click **Export Trimmed Video**
6. Output saved to `assets/output/`

### Keyboard Shortcuts (Video Player)
- Space: Play/Pause
- ←/→: Seek backward/forward
- F: Fullscreen

### Preset Buttons
- ⏪ **Start**: Set trim start to 0
- ⏩ **End**: Set trim end to video duration
- ⟲ **Reset**: Full video (0 to duration)
- 🔁 **Swap**: Swap start/end values

## Session State Management

### Scene Renderer Keys
```python
scene_config: dict       # All visual parameters
aspect_ratio: "16:9"|"9:16"
elapsed_time: float      # Animation playback position
is_playing: bool         # Animation state
show_guides: bool        # Safe area guides
speak_voiceover: bool    # Web Speech API
```

### Video Trimmer Keys
```python
trimmer_videos: list         # Scanned video list
trimmer_selected_idx: int    # Current video index
trimmer_video_path: str      # Full path to video
trimmer_video_duration: float
trimmer_video_metadata: dict
trimmer_start_time: float    # Trim start (seconds)
trimmer_end_time: float      # Trim end (seconds)
trimmer_current_time: float  # Playback position
trimmer_reencode: bool       # Export mode
trimmer_crf: int             # Re-encode quality
trimmer_export_status: str   # "success"|"error"|None
```

## Core Modules

### video_trimmer.py
```python
scan_videos(root_dir) -> List[Dict]           # Discover videos recursively
get_video_metadata(path) -> Dict              # Duration, resolution, codecs
format_time(seconds) -> str                   # MM:SS.mmm format
parse_time(str) -> float                      # Parse MM:SS.mmm or SS.mmm
generate_output_filename(input, start, end) -> Path
trim_video_ffmpeg(input, output, start, end, reencode, crf) -> bool
validate_trim_times(start, end, duration) -> (bool, str)
```

### video_trimmer_ui.py
```python
render_video_trimmer()           # Main entry point
render_header()                  # Tool header
render_video_section()           # Left panel: selector, player, timeline
render_controls_section()        # Right panel: export settings, buttons
render_video_selector()          # Dropdown with refresh/open folder
render_video_player()            # st.video wrapper
render_timeline()                # Visual timeline + Streamlit sliders
render_export_button()           # Validation + export execution
```

## Video Formats Supported
- Input: MP4, MOV, AVI, MKV, WebM, FLV, M4V
- Output: MP4 (H.264/AAC)

## Export Quality Settings
| Mode | Use Case | Speed | Accuracy |
|------|----------|-------|----------|
| Stream Copy | Quick cuts, same codec | Very fast | Keyframe |
| Re-encode (CRF 18) | High quality archive | Slow | Frame |
| Re-encode (CRF 23) | Default balance | Medium | Frame |
| Re-encode (CRF 28) | Small file size | Medium | Frame |

## Troubleshooting

### "ffprobe not found"
```bash
export PATH="$HOME/bin:$PATH"
which ffprobe  # Should show path
```

### "Exec format error"
- Binary architecture mismatch (Linux vs macOS)
- Reinstall macOS static builds from evermeet.cx

### Video won't play
- Browser blocks `file://` protocol
- Use `st.video(path)` which handles local files

### Trim validation errors
- Start must be < End
- End cannot exceed video duration
- Minimum duration: 0.1 seconds

## Integration

### Scene JSON Output Format
```json
{
  "color": "#0d1117",
  "text": "TITLE TEXT",
  "voice_text": "Voiceover script",
  "transform": {
    "text_position": "center",
    "text_size": 56,
    "text_color": "#ffd700",
    "fade_in": 0.5,
    "fade_out": 0.5,
    "ken_burns": {"enabled": true, "zoom_start": 1.0, "zoom_end": 1.08},
    "blur_background": true,
    "fit": "cover",
    "text_wrap_width": 28,
    "text_shadow": true,
    "text_bg_opacity": 0.6
  },
  "image": "assets/backgrounds/.../scene-01-1.png"
}
```

### Trimmed Video Naming
```
Input:  assets/videos/project/scene-01.mp4
Trim:   10.5s → 25.75s
Output: assets/output/scene-01_trim_00-10-500s-00-25-750s.mp4
```

## Development

### Adding New Tools
1. Create module in project root (e.g., `new_tool.py`)
2. Add `render_new_tool()` function
3. Import in `app.py`
4. Add navigation button in header
5. Add session state initialization
6. Add case in main content switch

### CSS Theming
All styling in `app.py` and `video_trimmer_ui.py` via `st.markdown(..., unsafe_allow_html=True)` with:
- Dark theme: `#090c10` background, `#e6edf3` text
- Accent: `#fbbf24` (amber/gold)
- Fonts: Inter + JetBrains Mono

## License
Internal tooling for AI Videos project.