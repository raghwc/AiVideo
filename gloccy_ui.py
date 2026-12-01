"""Streamlit interface for downloading and processing a video with Gloccy."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from scripts.download_and_gloccy import GLOCY_PRESETS

PROJECT_ROOT = Path(__file__).resolve().parent
DOWNLOAD_SCRIPT = PROJECT_ROOT / "scripts" / "download_and_gloccy.py"
VIDEO_DIR = PROJECT_ROOT / "assets" / "videos"
VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv"}


def _output_path(url: str, filename: str) -> Path:
    if filename.strip():
        name = filename.strip()
        if Path(name).name != name or Path(name).suffix.lower() != ".mp4":
            raise ValueError("Output filename must be a single .mp4 filename.")
    else:
        url_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        name = f"gloccy_{url_hash}_{timestamp}.mp4"
    return VIDEO_DIR / name


def _video_files() -> list[Path]:
    if not VIDEO_DIR.exists():
        return []
    return sorted(
        (
            path for path in VIDEO_DIR.rglob("*")
            if path.is_file() and path.suffix.lower() in VIDEO_SUFFIXES
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )


def _run_download(
    url: str,
    output_path: Path,
    preset: str,
    seconds: float,
    width: int,
    height: int,
    keep_audio: bool,
    start_time: float,
    cookies_from_browser: str,
    cookies_file: str,
) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(DOWNLOAD_SCRIPT),
        url,
        "--out",
        str(output_path),
        "--preset",
        preset,
        "--seconds",
        str(seconds),
        "--width",
        str(width),
        "--height",
        str(height),
        "--start-time",
        str(start_time),
    ]
    if keep_audio:
        command.append("--keep-audio")
    if cookies_from_browser:
        command.extend(["--cookies-from-browser", cookies_from_browser])
    elif cookies_file.strip():
        command.extend(["--cookies-file", cookies_file.strip()])

    return subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )


def render_gloccy_ui() -> None:
    st.subheader("Download & Gloccy")
    st.caption(
        "Paste a supported video URL, choose the download and effect settings, "
        "then preview the processed video below."
    )

    presets = ["None"] + list(GLOCY_PRESETS)
    with st.form("gloccy_download_form"):
        url = st.text_input(
            "Video URL",
            placeholder="Paste a YouTube Short, Instagram Reel, TikTok, or direct video URL",
            key="gloccy_url",
        )

        preset = st.selectbox(
            "Effect preset",
            presets,
            index=presets.index("glossy"),
            help="Choose the color and visual treatment applied to the video.",
        )
        if preset != "None":
            st.caption(GLOCY_PRESETS[preset]["description"])

        col_duration, col_start = st.columns(2)
        with col_duration:
            seconds = st.number_input(
                "Clip length (seconds)",
                min_value=0.0,
                value=0.0,
                step=1.0,
                help="Use 0 to process the full video.",
            )
        with col_start:
            start_time = st.number_input(
                "Start time (seconds)",
                min_value=0.0,
                value=0.0,
                step=1.0,
            )

        col_width, col_height = st.columns(2)
        with col_width:
            width = st.number_input("Output width", min_value=1, value=720, step=1)
        with col_height:
            height = st.number_input("Output height", min_value=1, value=1280, step=1)

        keep_audio = st.checkbox("Keep original audio", value=True)
        output_filename = st.text_input(
            "Output filename (optional)",
            placeholder="Leave blank to generate a unique filename",
            help="Videos are saved in assets/videos. If provided, use a single .mp4 filename.",
        )

        with st.expander("Authentication (optional)"):
            cookies_from_browser = st.selectbox(
                "Read cookies from browser",
                ["", "chrome", "firefox", "safari", "edge"],
                format_func=lambda value: value or "Do not use browser cookies",
            )
            cookies_file = st.text_input(
                "Or cookies.txt path",
                placeholder="Path to a Netscape-format cookies.txt file",
            )

        submitted = st.form_submit_button(
            "Download and process video",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        parsed_url = urlsplit(url.strip())
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            st.error("Enter a complete video URL starting with http:// or https://.")
        else:
            try:
                output_path = _output_path(url.strip(), output_filename)
            except ValueError as error:
                st.error(str(error))
            else:
                try:
                    with st.spinner("Downloading and processing video…"):
                        result = _run_download(
                            url=url.strip(),
                            output_path=output_path,
                            preset="none" if preset == "None" else preset,
                            seconds=seconds,
                            width=int(width),
                            height=int(height),
                            keep_audio=keep_audio,
                            start_time=start_time,
                            cookies_from_browser=cookies_from_browser,
                            cookies_file=cookies_file,
                        )
                    if not output_path.is_file():
                        st.error("The downloader completed but did not create the expected output video.")
                        if result.stdout.strip():
                            st.code(result.stdout)
                    else:
                        st.session_state["gloccy_last_output"] = str(output_path)
                        st.success(f"Video saved to {output_path.relative_to(PROJECT_ROOT)}")
                        if result.stdout.strip():
                            with st.expander("Processing log"):
                                st.code(result.stdout)
                except subprocess.CalledProcessError as error:
                    st.error("Video processing failed.")
                    details = error.stderr or error.stdout
                    if details:
                        st.code(details)
                except OSError as error:
                    st.error(f"Could not start the downloader: {error}")

    st.divider()
    st.subheader("Output videos")
    videos = _video_files()
    if not videos:
        st.info("Processed videos saved in assets/videos will appear here.")
        return

    last_output = st.session_state.get("gloccy_last_output")
    latest_path = None
    if last_output:
        last_path = Path(last_output)
        if last_path.is_file():
            latest_path = last_path
            st.markdown("#### Latest output")
            st.video(str(last_path))
            st.caption(str(last_path.relative_to(PROJECT_ROOT)))

    library_videos = [path for path in videos if path != latest_path]
    st.markdown(f"#### Video library · {len(videos)} video(s)")
    for index in range(0, len(library_videos), 2):
        columns = st.columns(2)
        for column, video_path in zip(columns, library_videos[index:index + 2]):
            with column:
                st.video(str(video_path))
                st.caption(str(video_path.relative_to(PROJECT_ROOT)))
