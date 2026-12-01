# Video Trimmer Tool - Implementation Plan

## Overview
Create a Streamlit-based video trimming tool that allows users to:
1. Select a video from `assets/videos/` (or subdirectories)
2. Preview the video with a timeline scrubber
3. Set trim start and trim end points via UI controls
4. Export the trimmed segment to `assets/output/`

## Tech Stack
- **Frontend**: Streamlit (existing framework in app.py)
- **Video Processing**: ffmpeg-python (already in requirements.txt)
- **Video Playback**: HTML5 `<video>` element with Streamlit components

---

## Architecture

### File Structure
```
/Users/raghav/Projects/AIVideos/
├── video_trimmer.py          # New main trimmer module
├── app.py                    # Existing - add navigation to trimmer
└── assets/
    ├── videos/               # Source videos (existing)
    └── output/               # Trimmed output (existing)
```

### Module Design

#### `video_trimmer.py` - Core Module
```python
# Key functions:
- list_videos() -> List[Dict]        # Scan assets/videos recursively
- get_video_info(path) -> Dict       # Duration, resolution, fps via ffprobe
- trim_video(input_path, start, end, output_path) -> bool
- format_time(seconds) -> str        # MM:SS.mmm display
```

#### Streamlit UI Components
1. **Video Selector** - Dropdown/file browser for assets/videos
2. **Video Player** - HTML5 video with custom controls
3. **Timeline Scrubber** - Visual timeline with drag handles
4. **Trim Controls** - Numeric inputs for start/end time
5. **Export Button** - Triggers ffmpeg trim and saves to assets/output

---

## UI/UX Design

### Layout (Wide Mode)
```
┌─────────────────────────────────────────────────────────────┐
│ Video Trimmer                                    [Back]     │
├─────────────────────────────────────────────────────────────┤
│  Video: [dropdown: assets/videos/**/*.mp4]  [Refresh]       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ████████████████████████████████████████████████████████   │
│  █  VIDEO PREVIEW (HTML5 <video>)                          █
│  █                                                         █
│  ████████████████████████████████████████████████████████   │
│                                                             │
│  ████████████████████████████████████████████████████████   │
│  █  TIMELINE                                                █
│  █  │██████████████████████████████████████████████████████││
│  █  ▲                                                    ▲  █
│  █  Start                                            End    █
│  ████████████████████████████████████████████████████████   │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│  Trim Start: [00:00.000]  Trim End: [00:10.000]  Duration  │
│  [Export Trimmed Video]  [Reset Selection]                  │
└─────────────────────────────────────────────────────────────┤
```

### Controls
- **Video Dropdown**: Recursive scan of `assets/videos/` showing relative paths
- **Timeline**: Visual bar with two draggable handles (start/end)
- **Numeric Inputs**: Precise time entry (MM:SS.mmm format)
- **Keyboard Shortcuts**: Space=play/pause, arrows=seek
- **Preview Loop**: Auto-loop between start/end when set

---

## Implementation Steps

### Phase 1: Core Video Module (`video_trimmer.py`)
- [ ] `scan_videos(root_dir)` - Recursive video file discovery
- [ ] `get_video_metadata(path)` - ffprobe for duration, dimensions, codec
- [ ] `trim_video_ffmpeg(input, output, start, end)` - Lossless/re-encode trim
- [ ] `generate_output_filename(input_path, start, end)` - Naming convention

### Phase 2: Streamlit UI
- [ ] Video selector dropdown with search/filter
- [ ] HTML5 video player component with custom controls
- [ ] Timeline component (CSS/JS or streamlit-slider based)
- [ ] Trim start/end numeric inputs (synced with timeline)
- [ ] Export button with progress indicator
- [ ] Success toast with output file path

### Phase 3: Integration
- [ ] Add navigation to app.py (sidebar or tab)
- [ ] Session state management for trim points
- [ ] Error handling (invalid times, ffmpeg errors, missing files)
- [ ] Cleanup temp files on error

---

## Technical Details

### FFmpeg Trim Command
```bash
# Fast/lossless (stream copy) - keyframe accurate
ffmpeg -ss START -i INPUT -t DURATION -c copy OUTPUT

# Precise (re-encode) - frame accurate
ffmpeg -ss START -i INPUT -t DURATION -c:v libx264 -c:a aac OUTPUT
```

**Decision**: Use stream copy (`-c copy`) for speed, with `-avoid_negative_ts make_zero` for timestamp issues. Note: cuts only on keyframes.

### Video Metadata Extraction
```python
import ffmpeg
probe = ffmpeg.probe(video_path)
duration = float(probe['format']['duration'])
video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
width, height = video_stream['width'], video_stream['height']
```

### Streamlit Video Player
Use `st.video()` for basic playback, or custom HTML5 `<video>` with:
- `currentTime` binding for programmatic seek
- `ontimeupdate` for timeline sync
- Custom controls overlay

---

## Configuration

### Constants
```python
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm'}
ASSETS_VIDEOS_DIR = Path("assets/videos")
ASSETS_OUTPUT_DIR = Path("assets/output")
DEFAULT_TRIM_FORMAT = "{stem}_trim_{start}s-{end}s{suffix}"
```

### Session State Keys
```python
"trimmer_selected_video"
"trimmer_start_time"
"trimmer_end_time"
"trimmer_video_duration"
"trimmer_is_playing"
```

---

## Error Handling
- Missing ffmpeg: Show install instructions
- Invalid time range: Validate start < end, within duration
- Permission errors: Check write access to output dir
- Corrupt video: Catch ffprobe/ffmpeg errors gracefully

---

## Testing Checklist
- [ ] Load various video formats (mp4, mov, mkv)
- [ ] Trim at start, middle, end of video
- [ ] Very short trims (< 1 second)
- [ ] Full video trim (start=0, end=duration)
- [ ] Special characters in filenames
- [ ] Large files (> 100MB)
- [ ] Output plays correctly in browser/player

---

## Future Enhancements
- [ ] Multi-segment trim (cut multiple sections)
- [ ] Preview trimmed segment before export
- [ ] Batch trim multiple videos
- [ ] Preset aspect ratios (9:16, 16:9, 1:1)
- [ ] Fade in/out audio transitions
- [ ] Thumbnail generation for timeline
- [ ] Waveform visualization for audio-based trimming