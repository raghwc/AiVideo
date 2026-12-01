import streamlit as st
from pathlib import Path
from typing import List, Dict, Optional
import json

from video_trimmer import (
    scan_videos,
    get_video_metadata,
    format_time,
    parse_time,
    generate_output_filename,
    trim_video_ffmpeg,
    validate_trim_times,
    ASSETS_VIDEOS_DIR,
    ASSETS_OUTPUT_DIR
)


def render_video_trimmer():
    """Main entry point for the video trimmer UI."""
    st.set_page_config(page_title="Video Trimmer", layout="wide")
    
    # Initialize session state
    init_session_state()
    
    # Custom CSS
    inject_css()
    
    # Header
    render_header()
    
    # Main content
    left_col, right_col = st.columns([3, 1])
    
    with left_col:
        render_video_section()
    
    with right_col:
        render_controls_section()
    
    # Handle auto-refresh for playback
    handle_playback()


def init_session_state():
    """Initialize all session state keys for the trimmer."""
    defaults = {
        "trimmer_videos": [],
        "trimmer_selected_idx": 0,
        "trimmer_video_path": "",
        "trimmer_video_duration": 0.0,
        "trimmer_video_metadata": {},
        "trimmer_start_time": 0.0,
        "trimmer_end_time": 0.0,
        "trimmer_is_playing": False,
        "trimmer_current_time": 0.0,
        "trimmer_show_preview": False,
        "trimmer_export_status": None,
        "trimmer_export_message": "",
        "trimmer_reencode": False,
    }
    
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    
    # Load videos on first run
    if not st.session_state.trimmer_videos:
        refresh_video_list()


def inject_css():
    """Inject custom CSS for the trimmer UI."""
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');
    
    .stApp { background-color: #090c10; color: #e6edf3; font-family: 'Inter', sans-serif; }
    .block-container { padding-top: 0rem !important; max-width: 100% !important; padding-left: 1rem !important; padding-right: 1rem !important; }
    
    /* Video player container */
    .video-container {
        background: #0d1117;
        border: 1px solid #30363d;
        border-radius: 16px;
        overflow: hidden;
        position: relative;
        max-width: 300px;
        margin: 0 auto;
    }
    .video-container video {
        width: 100%;
        height: auto;
        display: block;
        background: #000;
    }
    /* Constrain st.video element */
    .stVideo { max-width: 400px !important; margin: 0 auto !important; }
    .stVideo video { width: 100% !important; height: auto !important; }
    
    /* Timeline */
    .timeline-container {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 12px;
        padding: 1rem;
        margin-top: 1rem;
    }
    .timeline-track {
        height: 8px;
        background: #30363d;
        border-radius: 4px;
        position: relative;
        cursor: pointer;
        overflow: visible;
    }
    .timeline-fill {
        height: 100%;
        background: linear-gradient(90deg, #fbbf24, #f59e0b);
        border-radius: 4px;
        position: absolute;
        top: 0;
    }
    .timeline-handle {
        width: 20px;
        height: 20px;
        background: #fbbf24;
        border: 2px solid #0d1117;
        border-radius: 50%;
        position: absolute;
        top: 50%;
        transform: translate(-50%, -50%);
        cursor: ew-resize;
        box-shadow: 0 2px 8px rgba(0,0,0,0.4);
        z-index: 10;
    }
    .timeline-handle:hover {
        box-shadow: 0 0 12px rgba(251,191,36,0.6);
        transform: translate(-50%, -50%) scale(1.15);
    }
    .timeline-markers {
        display: flex;
        justify-content: space-between;
        margin-top: 0.5rem;
        font-size: 11px;
        color: #8b949e;
        font-family: 'JetBrains Mono', monospace;
    }
    
    /* Time inputs */
    .time-input-group {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 1rem;
    }
    .time-input-label {
        font-size: 11px;
        color: #8b949e;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.5rem;
    }
    .time-input-row {
        display: flex;
        gap: 1rem;
        align-items: end;
    }
    .time-input-field {
        flex: 1;
    }
    
    /* Export button */
    .export-btn {
        width: 100%;
        padding: 0.875rem;
        font-size: 14px;
        font-weight: 600;
    }
    
    /* Status messages */
    .status-success {
        background: rgba(52, 211, 153, 0.1);
        border: 1px solid #34d399;
        color: #34d399;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        margin-bottom: 1rem;
    }
    .status-error {
        background: rgba(251, 113, 133, 0.1);
        border: 1px solid #fb7185;
        color: #fb7185;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        margin-bottom: 1rem;
    }
    .status-info {
        background: rgba(56, 189, 248, 0.1);
        border: 1px solid #38bdf8;
        color: #38bdf8;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        margin-bottom: 1rem;
    }
    
    /* Video info */
    .video-info {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 1rem;
        font-size: 12px;
    }
    .video-info-row {
        display: flex;
        justify-content: space-between;
        padding: 0.25rem 0;
        border-bottom: 1px solid #21262d;
    }
    .video-info-row:last-child { border-bottom: none; }
    .video-info-label { color: #8b949e; }
    .video-info-value { color: #e6edf3; font-family: 'JetBrains Mono', monospace; }
    
    /* Dropdown styling */
    .stSelectbox > div > div {
        background: #161b22 !important;
        border-color: #30363d !important;
        color: white !important;
    }
    
    /* Slider styling */
    .stSlider > div > div > div > div {
        background: #fbbf24 !important;
    }
    .stSlider > div > div > div > div[role="slider"] {
        background: #fbbf24 !important;
        box-shadow: 0 0 8px rgba(251,191,36,0.4) !important;
        border: 2px solid #0d1117 !important;
    }
    
    /* Number input */
    .stNumberInput > div > div > input {
        background: #161b22 !important;
        border-color: #30363d !important;
        color: white !important;
        border-radius: 8px !important;
    }
    
    /* Checkbox */
    .stCheckbox > label { color: #e6edf3 !important; font-size: 13px !important; }
    
    /* Button */
    .stButton > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #fbbf24, #f59e0b) !important;
        border: none !important;
        color: #090c10 !important;
    }
    .stButton > button[kind="secondary"] {
        background: #161b22 !important;
        border: 1px solid #30363d !important;
        color: #e6edf3 !important;
    }
    
    /* Header */
    .fixed-header {
        position: sticky;
        top: 0;
        z-index: 100;
        background: #0d1117;
        border-bottom: 1px solid #30363d;
        padding: 0.75rem 1rem;
        margin: -1rem -1rem 1rem -1rem;
    }
    .main-content { padding-top: 1rem !important; }
    
    /* Expander */
    div[data-testid="stExpander"] {
        background: #0d1117 !important;
        border: 1px solid #30363d !important;
        border-radius: 12px !important;
    }
    div[data-testid="stExpander"] summary { color: #e6edf3 !important; }
    
    /* Code block */
    .stCodeBlock { background: #161b22 !important; border: 1px solid #30363d !important; border-radius: 12px !important; }
    .stCodeBlock code { color: #e6edf3 !important; }
    .stCodeBlock pre { color: #e6edf3 !important; background: transparent !important; }
    </style>
    """, unsafe_allow_html=True)


def render_header():
    """Render the fixed header."""
    st.markdown("""
    <div class="fixed-header">
        <div style="display:flex;align-items:center;justify-content:space-between;">
            <div style="display:flex;align-items:center;gap:1rem;">
                <div style="width:40px;height:40px;border-radius:12px;background:linear-gradient(135deg,#fbbf24,#f59e0b);display:flex;align-items:center;justify-content:center;color:#090c10;font-weight:900;font-size:20px;">✂</div>
                <div>
                    <h1 style="font-weight:800;font-size:1.125rem;color:white;margin:0;">Video Trimmer</h1>
                    <p style="font-size:12px;color:#8b949e;margin:0;">Select video → Set trim points → Export to assets/output</p>
                </div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def refresh_video_list():
    """Refresh the video list from assets/videos."""
    videos = scan_videos()
    st.session_state.trimmer_videos = videos
    if videos and st.session_state.trimmer_selected_idx >= len(videos):
        st.session_state.trimmer_selected_idx = 0
    if videos:
        load_selected_video()


def load_selected_video():
    """Load metadata for the currently selected video."""
    idx = st.session_state.trimmer_selected_idx
    videos = st.session_state.trimmer_videos
    
    if not videos or idx >= len(videos):
        return
    
    video = videos[idx]
    st.session_state.trimmer_video_path = video["path"]
    
    try:
        metadata = get_video_metadata(video["path"])
        st.session_state.trimmer_video_metadata = metadata
        st.session_state.trimmer_video_duration = metadata.get("duration", 0)
        
        # Reset trim points to full video
        st.session_state.trimmer_start_time = 0.0
        st.session_state.trimmer_end_time = metadata.get("duration", 0)
        st.session_state.trimmer_current_time = 0.0
        st.session_state.trimmer_is_playing = False
    except Exception as e:
        st.session_state.trimmer_video_metadata = {}
        st.session_state.trimmer_video_duration = 0
        st.error(f"Failed to load video: {e}")


def render_video_section():
    """Render the video player and timeline."""
    st.markdown('<div class="main-content">', unsafe_allow_html=True)
    
    # Video selector
    render_video_selector()
    
    # Video info
    render_video_info()
    
    # Video player
    render_video_player()
    
    # Timeline
    render_timeline()
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_video_selector():
    """Render the video selection dropdown."""
    videos = st.session_state.trimmer_videos
    
    col1, col2, col3 = st.columns([6, 1, 1])
    
    with col1:
        if videos:
            options = [f"{v['relative_path']} ({format_bytes(v['size_bytes'])})" for v in videos]
            current_idx = min(st.session_state.trimmer_selected_idx, len(videos) - 1)
            
            selected = st.selectbox(
                "Video",
                options=range(len(videos)),
                format_func=lambda i: options[i],
                index=current_idx,
                key="trimmer_video_select",
                label_visibility="collapsed"
            )
            
            if selected != st.session_state.trimmer_selected_idx:
                st.session_state.trimmer_selected_idx = selected
                load_selected_video()
                st.rerun()
        else:
            st.selectbox("Video", options=[], disabled=True, label_visibility="collapsed")
    
    with col2:
        if st.button("🔄 Refresh", key="trimmer_refresh", use_container_width=True):
            refresh_video_list()
            st.rerun()
    
    with col3:
        if st.button("📁 Open Folder", key="trimmer_open_folder", use_container_width=True):
            import subprocess
            subprocess.run(["open", str(ASSETS_VIDEOS_DIR.absolute())])


def render_video_info():
    """Render video metadata info."""
    meta = st.session_state.trimmer_video_metadata
    if not meta:
        return
    
    duration = meta.get("duration", 0)
    width = meta.get("width", 0)
    height = meta.get("height", 0)
    fps = meta.get("fps", 0)
    codec = meta.get("codec", "")
    bitrate = meta.get("bitrate", 0)
    
    st.markdown(f"""
    <div class="video-info">
        <div class="video-info-row">
            <span class="video-info-label">Duration</span>
            <span class="video-info-value">{format_time(duration)}</span>
        </div>
        <div class="video-info-row">
            <span class="video-info-label">Resolution</span>
            <span class="video-info-value">{width} × {height}</span>
        </div>
        <div class="video-info-row">
            <span class="video-info-label">Frame Rate</span>
            <span class="video-info-value">{fps:.2f} fps</span>
        </div>
        <div class="video-info-row">
            <span class="video-info-label">Codec</span>
            <span class="video-info-value">{codec}</span>
        </div>
        <div class="video-info-row">
            <span class="video-info-label">Bitrate</span>
            <span class="video-info-value">{format_bitrate(bitrate)}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_video_player():
    """Render video player using st.video."""
    video_path = st.session_state.trimmer_video_path
    if not video_path:
        st.markdown("""
        <div class="video-container" style="height: 360px; display: flex; align-items: center; justify-content: center;">
            <div style="text-align: center; color: #8b949e;">
                <div style="font-size: 48px; margin-bottom: 1rem;">📹</div>
                <div>No video selected</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        return
    
    # Use st.video for local file playback (works with file paths)
    st.video(video_path)
    
    # Current time display
    st.caption(f"Current: {format_time(st.session_state.trimmer_current_time)} / {format_time(st.session_state.trimmer_video_duration)}")


def render_timeline():
    """Render the timeline with trim controls using Streamlit sliders."""
    duration = st.session_state.trimmer_video_duration
    start = st.session_state.trimmer_start_time
    end = st.session_state.trimmer_end_time
    
    if duration <= 0:
        return
    
    trim_duration = end - start
    
    # Visual timeline display
    start_pct = (start / duration) * 100
    end_pct = (end / duration) * 100
    current_pct = (st.session_state.trimmer_current_time / duration) * 100
    
    st.markdown(f"""
    <div class="timeline-container">
        <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem; font-size: 12px;">
            <span style="color: #fbbf24;">Trim Start: {format_time(start)}</span>
            <span style="color: #8b949e;">Duration: {format_time(trim_duration)}</span>
            <span style="color: #fb7185;">Trim End: {format_time(end)}</span>
        </div>
        <div class="timeline-track" style="position: relative;">
            <div class="timeline-fill" style="left: {start_pct}%; width: {end_pct - start_pct}%;"></div>
            <div class="timeline-handle" style="left: {start_pct}%;" title="Drag Start"></div>
            <div class="timeline-handle" style="left: {end_pct}%;" title="Drag End"></div>
            <div class="timeline-handle" style="left: {current_pct}%; background: #38bdf8; pointer-events: none; z-index: 5;"></div>
        </div>
        <div class="timeline-markers">
            <span>0:00.000</span>
            <span>{format_time(duration / 2)}</span>
            <span>{format_time(duration)}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Streamlit sliders for reliable trim control
    col1, col2 = st.columns(2)
    
    with col1:
        new_start = st.slider(
            "Trim Start",
            min_value=0.0,
            max_value=max(0.0, duration - 0.1),
            value=start,
            step=0.1,
            format="%.1fs",
            key="trimmer_start_slider",
            on_change=on_slider_start_change
        )
    
    with col2:
        new_end = st.slider(
            "Trim End",
            min_value=0.1,
            max_value=duration,
            value=end,
            step=0.1,
            format="%.1fs",
            key="trimmer_end_slider",
            on_change=on_slider_end_change
        )
    
    # Quick preset buttons
    pc1, pc2, pc3, pc4 = st.columns(4)
    with pc1:
        if st.button("⏪ Start", key="preset_start", use_container_width=True, help="Set start to 0"):
            set_trim_times(0, st.session_state.trimmer_end_time)
    with pc2:
        if st.button("⏩ End", key="preset_end", use_container_width=True, help="Set end to duration"):
            set_trim_times(st.session_state.trimmer_start_time, duration)
    with pc3:
        if st.button("⟲ Reset", key="preset_reset", use_container_width=True, help="Reset to full video"):
            set_trim_times(0, duration)
    with pc4:
        if st.button("🔁 Swap", key="preset_swap", use_container_width=True, help="Swap start/end"):
            set_trim_times(st.session_state.trimmer_end_time, st.session_state.trimmer_start_time)


def on_slider_start_change():
    """Handle start slider change."""
    new_start = st.session_state.trimmer_start_slider
    end = st.session_state.trimmer_end_time
    duration = st.session_state.trimmer_video_duration
    
    if new_start >= end:
        new_start = max(0, end - 0.1)
    if new_start < 0:
        new_start = 0
    
    st.session_state.trimmer_start_time = new_start
    st.session_state.trimmer_current_time = new_start
    st.rerun()


def on_slider_end_change():
    """Handle end slider change."""
    start = st.session_state.trimmer_start_time
    new_end = st.session_state.trimmer_end_slider
    duration = st.session_state.trimmer_video_duration
    
    if new_end <= start:
        new_end = min(duration, start + 0.1)
    if new_end > duration:
        new_end = duration
    
    st.session_state.trimmer_end_time = new_end
    st.rerun()


def render_controls_section():
    """Render the right panel with export controls."""
    st.markdown('<div class="main-content">', unsafe_allow_html=True)
    
    # Export settings
    with st.expander("Export Settings", expanded=True):
        st.session_state.trimmer_reencode = st.checkbox(
            "Re-encode (frame accurate)",
            value=st.session_state.trimmer_reencode,
            help="Unchecked = fast stream copy (keyframe accurate). Checked = re-encode for precise cuts."
        )
        
        if st.session_state.trimmer_reencode:
            crf = st.slider("Quality (CRF)", 18, 28, 23, help="Lower = better quality, larger file")
            st.session_state.trimmer_crf = crf
        else:
            st.session_state.trimmer_crf = 23
    
    # Export button
    render_export_button()
    
    # Status messages
    render_status_messages()
    
    # Output folder
    st.markdown("---")
    if st.button("📂 Open Output Folder", key="open_output", use_container_width=True):
        import subprocess
        subprocess.run(["open", str(ASSETS_OUTPUT_DIR.absolute())])
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_export_button():
    """Render the export button with validation."""
    duration = st.session_state.trimmer_video_duration
    start = st.session_state.trimmer_start_time
    end = st.session_state.trimmer_end_time
    video_path = st.session_state.trimmer_video_path
    
    valid, msg = validate_trim_times(start, end, duration)
    
    if not valid:
        st.markdown(f'<div class="status-error">⚠ {msg}</div>', unsafe_allow_html=True)
        st.button("Export Trimmed Video", disabled=True, use_container_width=True, key="export_disabled")
        return
    
    trim_duration = end - start
    output_path = generate_output_filename(video_path, start, end)
    
    st.markdown(f"""
    <div class="status-info">
        <strong>Ready to export</strong><br>
        Source: {Path(video_path).name}<br>
        Trim: {format_time(start)} → {format_time(end)} ({format_time(trim_duration)})<br>
        Output: {output_path.name}
    </div>
    """, unsafe_allow_html=True)
    
    if st.button("💾 Export Trimmed Video", key="export_btn", use_container_width=True, type="primary"):
        do_export(video_path, output_path, start, end)


def do_export(input_path: str, output_path: Path, start: float, end: float):
    """Execute the video trim export."""
    reencode = st.session_state.trimmer_reencode
    crf = st.session_state.get("trimmer_crf", 23)
    
    with st.spinner(f"Exporting {'(re-encoding)' if reencode else '(stream copy)'}..."):
        try:
            trim_video_ffmpeg(input_path, str(output_path), start, end, reencode=reencode, crf=crf)
            
            # Get output file size
            size = output_path.stat().st_size
            
            st.session_state.trimmer_export_status = "success"
            st.session_state.trimmer_export_message = f"Exported to {output_path.name} ({format_bytes(size)})"
            st.success(st.session_state.trimmer_export_message)
            st.balloons()
            
        except Exception as e:
            st.session_state.trimmer_export_status = "error"
            st.session_state.trimmer_export_message = str(e)
            st.error(f"Export failed: {e}")


def render_status_messages():
    """Render any pending status messages."""
    if st.session_state.trimmer_export_status == "success":
        st.markdown(f'<div class="status-success">✅ {st.session_state.trimmer_export_message}</div>', unsafe_allow_html=True)
    elif st.session_state.trimmer_export_status == "error":
        st.markdown(f'<div class="status-error">❌ {st.session_state.trimmer_export_message}</div>', unsafe_allow_html=True)


def handle_playback():
    """Handle video playback auto-advance."""
    if st.session_state.trimmer_is_playing:
        # This would need a more sophisticated approach with st.rerun
        # For now, playback is controlled via the video element
        pass


def format_bytes(bytes_val: int) -> str:
    """Format bytes as human readable string."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} TB"


def format_bitrate(bitrate: int) -> str:
    """Format bitrate as human readable string."""
    if bitrate >= 1_000_000:
        return f"{bitrate / 1_000_000:.1f} Mbps"
    elif bitrate >= 1_000:
        return f"{bitrate / 1_000:.1f} Kbps"
    return f"{bitrate} bps"


# Standalone runner
if __name__ == "__main__":
    render_video_trimmer()