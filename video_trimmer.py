from pathlib import Path
from typing import List, Dict, Optional, Tuple
import ffmpeg
import json
import re


VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm', '.flv', '.m4v'}
ASSETS_VIDEOS_DIR = Path("assets/videos")
ASSETS_OUTPUT_DIR = Path("assets/output")
DEFAULT_TRIM_FORMAT = "{stem}_trim_{start}s-{end}s{suffix}"


def scan_videos(root_dir: Path = ASSETS_VIDEOS_DIR) -> List[Dict]:
    """Recursively scan for video files in the assets/videos directory."""
    videos = []
    if not root_dir.exists():
        return videos

    for video_path in root_dir.rglob("*"):
        if video_path.is_file() and video_path.suffix.lower() in VIDEO_EXTENSIONS:
            rel_path = video_path.relative_to(root_dir)
            videos.append({
                "path": str(video_path),
                "relative_path": str(rel_path),
                "name": video_path.name,
                "stem": video_path.stem,
                "suffix": video_path.suffix,
                "size_bytes": video_path.stat().st_size,
                "parent_dir": str(rel_path.parent) if rel_path.parent != Path(".") else ""
            })
    
    videos.sort(key=lambda v: v["relative_path"].lower())
    return videos


def get_video_metadata(video_path: str) -> Dict:
    """Extract video metadata using ffprobe."""
    try:
        probe = ffmpeg.probe(video_path)
        format_info = probe.get('format', {})
        duration = float(format_info.get('duration', 0))
        bitrate = int(format_info.get('bit_rate', 0))
        format_name = format_info.get('format_name', '')

        video_stream = None
        audio_stream = None
        for stream in probe.get('streams', []):
            if stream.get('codec_type') == 'video' and video_stream is None:
                video_stream = stream
            elif stream.get('codec_type') == 'audio' and audio_stream is None:
                audio_stream = stream

        result = {
            "duration": duration,
            "bitrate": bitrate,
            "format": format_name,
            "size_bytes": int(format_info.get('size', 0))
        }

        if video_stream:
            result.update({
                "width": video_stream.get('width', 0),
                "height": video_stream.get('height', 0),
                "codec": video_stream.get('codec_name', ''),
                "fps": eval(video_stream.get('r_frame_rate', '0/1')) if video_stream.get('r_frame_rate') else 0,
                "pix_fmt": video_stream.get('pix_fmt', ''),
            })

        if audio_stream:
            result.update({
                "audio_codec": audio_stream.get('codec_name', ''),
                "audio_channels": audio_stream.get('channels', 0),
                "audio_sample_rate": int(audio_stream.get('sample_rate', 0)),
            })

        return result
    except ffmpeg.Error as e:
        stderr = e.stderr.decode() if e.stderr else str(e)
        raise RuntimeError(f"ffprobe failed: {stderr}")
    except Exception as e:
        raise RuntimeError(f"Failed to get video metadata: {e}")


def format_time(seconds: float) -> str:
    """Format seconds as MM:SS.mmm"""
    if seconds < 0:
        seconds = 0
    minutes = int(seconds // 60)
    secs = seconds % 60
    return f"{minutes:02d}:{secs:06.3f}"


def parse_time(time_str: str) -> float:
    """Parse MM:SS.mmm or SS.mmm format to seconds."""
    time_str = time_str.strip()
    parts = time_str.split(':')
    if len(parts) == 2:
        minutes = float(parts[0])
        seconds = float(parts[1])
        return minutes * 60 + seconds
    elif len(parts) == 1:
        return float(parts[0])
    return 0.0


def generate_output_filename(input_path: str, start: float, end: float, 
                              output_dir: Path = ASSETS_OUTPUT_DIR,
                              format_template: str = DEFAULT_TRIM_FORMAT) -> Path:
    """Generate output filename for trimmed video."""
    input_path = Path(input_path)
    stem = input_path.stem
    suffix = input_path.suffix
    
    start_str = format_time(start).replace(':', '-').replace('.', '-')
    end_str = format_time(end).replace(':', '-').replace('.', '-')
    
    filename = format_template.format(
        stem=stem,
        suffix=suffix,
        start=start_str,
        end=end_str
    )
    
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir / filename


def trim_video_ffmpeg(input_path: str, output_path: str, start: float, end: float,
                       reencode: bool = False, crf: int = 23) -> bool:
    """
    Trim video using ffmpeg.
    
    Args:
        input_path: Source video path
        output_path: Destination video path
        start: Start time in seconds
        end: End time in seconds
        reencode: If True, re-encode for frame accuracy. If False, stream copy (keyframe accuracy)
        crf: Quality for re-encoding (lower = better quality, 18-28 typical)
    
    Returns:
        True if successful, False otherwise
    """
    duration = end - start
    if duration <= 0:
        raise ValueError("End time must be greater than start time")
    
    try:
        input_stream = ffmpeg.input(input_path, ss=start, t=duration)
        
        if reencode:
            output_stream = ffmpeg.output(
                input_stream,
                output_path,
                vcodec='libx264',
                acodec='aac',
                crf=crf,
                preset='fast',
                avoid_negative_ts='make_zero',
                movflags='+faststart'
            )
        else:
            output_stream = ffmpeg.output(
                input_stream,
                output_path,
                c='copy',
                avoid_negative_ts='make_zero'
            )
        
        ffmpeg.run(output_stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)
        return True
        
    except ffmpeg.Error as e:
        stderr = e.stderr.decode() if e.stderr else str(e)
        raise RuntimeError(f"ffmpeg trim failed: {stderr}")
    except Exception as e:
        raise RuntimeError(f"Trim failed: {e}")


def validate_trim_times(start: float, end: float, duration: float) -> Tuple[bool, str]:
    """Validate trim start/end times against video duration."""
    if start < 0:
        return False, "Start time cannot be negative"
    if end > duration:
        return False, f"End time ({format_time(end)}) exceeds video duration ({format_time(duration)})"
    if start >= end:
        return False, "Start time must be less than end time"
    if end - start < 0.1:
        return False, "Trim duration too short (minimum 0.1 seconds)"
    return True, ""


def get_video_info_cached(video_path: str, cache: Dict = None) -> Dict:
    """Get video metadata with optional caching."""
    if cache is not None and video_path in cache:
        return cache[video_path]
    
    metadata = get_video_metadata(video_path)
    if cache is not None:
        cache[video_path] = metadata
    return metadata