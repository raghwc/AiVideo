#!/usr/bin/env python3
"""Render professional-quality videos from a JSON scene plan using FFmpeg."""

from __future__ import annotations

import argparse
from functools import lru_cache
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEXT_COLORS = ["white", "#fef08a", "#bae6fd", "#fecdd3", "#bbf7d0", "#ddd6fe"]
DEFAULT_ENGLISH_FONT = "/System/Library/Fonts/Geneva.ttf"
DEFAULT_HINDI_FONT = "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc"
VALID_TRANSITIONS = {
    "fade", "fadewhite", "fadeblack",
    "slideleft", "slideright", "slideup", "slidedown",
    "circlecrop", "circleopen", "circleclose",
}


def binary(name: str) -> str:
    local = ROOT / "bin" / name
    if local.exists():
        return str(local)
    found = shutil.which(name)
    if found:
        return found
    raise RuntimeError(f"'{name}' was not found. Install FFmpeg first.")


@lru_cache(maxsize=1)
def ffmpeg_has_drawtext() -> bool:
    result = subprocess.run(
        [binary("ffmpeg"), "-hide_banner", "-filters"],
        capture_output=True,
        text=True,
        check=True,
    )
    return any(
        len(fields := line.split()) > 1 and fields[1] == "drawtext"
        for line in (result.stdout + result.stderr).splitlines()
    )


def create_text_overlay(
    text: str,
    output: Path,
    width: int,
    height: int,
    font_file: Path,
    size: int,
    color: str,
    align: str,
    position: str,
    transform: dict,
) -> None:
    try:
        from PIL import Image, ImageColor, ImageDraw, ImageFont
    except ImportError as error:
        raise RuntimeError(
            "This FFmpeg build lacks drawtext. Install Pillow or use an FFmpeg "
            "build with libfreetype support."
        ) from error

    font = (
        ImageFont.truetype(str(font_file), size=size)
        if font_file.exists()
        else ImageFont.load_default(size=size)
    )
    align = align if align in {"left", "center", "right"} else "center"
    pad = int(transform.get("text_padding", 24))
    bg_opacity = max(0.0, min(1.0, float(transform.get("text_bg_opacity", 0.45))))
    shadow = bool(transform.get("text_shadow", True))
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    bbox = draw.multiline_textbbox((0, 0), text, font=font, align=align, spacing=4)
    text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]

    if align == "right":
        text_x = width - text_width - pad
    elif align == "left":
        text_x = pad
    else:
        text_x = (width - text_width) / 2

    if position == "center":
        text_y = (height - text_height) / 2
    elif position == "lower_third":
        text_y = height * 0.78
    elif position == "bottom":
        text_y = height - text_height - pad
    elif position == "top":
        text_y = pad
    else:
        x_value = transform.get("text_x", "(w-text_w)/2")
        y_value = transform.get("text_y", "(h-text_h)/2")
        try:
            if align not in {"left", "right"} and x_value != "(w-text_w)/2":
                text_x = float(x_value)
            if y_value != "(h-text_h)/2":
                text_y = float(y_value)
        except (TypeError, ValueError) as error:
            raise ValueError(
                "Pillow text fallback supports numeric text_x/text_y positions only."
            ) from error

    left, top = text_x - pad, text_y - pad
    right, bottom = text_x + text_width + pad, text_y + text_height + pad
    draw.rectangle(
        (left, top, right, bottom),
        fill=(0, 0, 0, round(bg_opacity * 255)),
    )
    origin = (text_x - bbox[0], text_y - bbox[1])
    if shadow:
        draw.multiline_text(
            (origin[0] + 2, origin[1] + 2),
            text,
            font=font,
            fill=(0, 0, 0, 204),
            align=align,
            spacing=4,
        )
    draw.multiline_text(
        origin,
        text,
        font=font,
        fill=ImageColor.getcolor(color, "RGBA"),
        align=align,
        spacing=4,
    )
    canvas.save(output)


def run(command: list[str]) -> None:
    print("+", " ".join(command))
    subprocess.run(command, check=True)


def require_binary(name: str) -> None:
    binary(name)


def validate_plan(plan: dict) -> None:
    for key in ("width", "height", "fps", "scenes", "output"):
        if key not in plan:
            raise ValueError(f"Plan is missing required field: {key}")
    if not plan["scenes"]:
        raise ValueError("Plan must contain at least one scene")
    sync_mode = plan.get("sync_mode", "global")
    for index, scene in enumerate(plan["scenes"], start=1):
        if sync_mode != "per_scene" or scene.get("duration"):
            if float(scene.get("duration", 0)) <= 0:
                raise ValueError(f"Scene {index} must have a positive duration")
        if not scene.get("image") and not scene.get("video") and not scene.get("color"):
            raise ValueError(f"Scene {index} needs either 'image', 'video', or 'color'")
    transitions = plan.get("transitions") or []
    for index, tr in enumerate(transitions, start=1):
        ttype = tr.get("type", "fade")
        if ttype not in VALID_TRANSITIONS:
            raise ValueError(f"Transition {index} has invalid type: {ttype}")
        if float(tr.get("duration", 0)) < 0:
            raise ValueError(f"Transition {index} duration must not be negative")


def render_scene(scene: dict, index: int, plan: dict, workdir: Path) -> Path:
    width, height, fps = int(plan["width"]), int(plan["height"]), int(plan["fps"])
    duration = float(scene["duration"])
    output = workdir / f"scene-{index:03d}.mp4"
    transform = scene.get("transform", {})

    # Image rotation: cycle through all images in photos_directory every N seconds
    rotate_images = transform.get("rotate_images", True)
    image_interval = float(transform.get("image_interval", 5.0))
    photos_dir = ROOT / plan.get("photos_directory", "assets/backgrounds/selected-topic")

    if scene.get("video"):
        video = ROOT / scene["video"]
        if not video.exists():
            raise FileNotFoundError(f"Scene video does not exist: {video}")
        # Loop the clip so a short (e.g. 5s) background fills the whole scene.
        input_args = ["-stream_loop", "-1", "-i", str(video)]
        label = "[0:v]"
    elif rotate_images and not scene.get("image"):
        # Collect all images from photos directory for rotation
        image_files = sorted([
            f for f in photos_dir.iterdir()
            if f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp']
        ]) if photos_dir.exists() else []

        if image_files:
            # Calculate segments needed for the scene duration
            num_segments = int(duration / image_interval) + (1 if duration % image_interval > 0 else 0)
            segments = []
            for i in range(num_segments):
                seg_start = i * image_interval
                seg_dur = min(image_interval, duration - seg_start)
                if seg_dur > 0:
                    img = image_files[i % len(image_files)]
                    segments.append((img, seg_dur))

            # Build input args for each image segment
            input_args = []
            for img, seg_dur in segments:
                input_args.extend(["-loop", "1", "-t", str(seg_dur), "-i", str(img)])

            # Build filter to scale/pad each segment and concatenate
            filter_parts = []
            for i in range(len(segments)):
                filter_parts.append(
                    f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[v{i}]"
                )
            concat_inputs = "".join(f"[v{i}]" for i in range(len(segments)))
            filter_parts.append(f"{concat_inputs}concat=n={len(segments)}:v=1:a=0[vcat]")

            # Store the concat filter and segment count for later use
            scene["_concat_filter"] = ";".join(filter_parts)
            scene["_num_image_segments"] = len(segments)
            label = "[vcat]"
        else:
            input_args = ["-f", "lavfi", "-i",
                          f"color=c={scene['color']}:s={width}x{height}:r={fps}"]
            label = "[0:v]"
    elif scene.get("video"):
        video = ROOT / scene["video"]
        if video.exists():
            input_args = ["-i", str(video)]
            label = "[0:v]"
        else:
            # Fall back to color background if video doesn't exist
            input_args = ["-f", "lavfi", "-i",
                          f"color=c={scene['color']}:s={width}x{height}:r={fps}"]
            label = "[0:v]"
    elif scene.get("image"):
        image = ROOT / scene["image"]
        if not image.exists():
            raise FileNotFoundError(f"Scene image does not exist: {image}")
        input_args = ["-loop", "1", "-i", str(image)]
        label = "[0:v]"
    else:
        input_args = ["-f", "lavfi", "-i",
                      f"color=c={scene['color']}:s={width}x{height}:r={fps}"]
        label = "[0:v]"

    preset = plan.get("encoding_preset", "medium")
    crf = int(plan.get("crf", 20))

    filter_parts = []
    # Prepend concat filter for image rotation if it was set up
    num_image_segments = 0
    if "_concat_filter" in scene:
        filter_parts.append(scene.pop("_concat_filter"))
        # Count how many image segments were used (stored in scene temporarily)
        num_image_segments = scene.pop("_num_image_segments", 0)
    cur = label
    counter = num_image_segments

    def link(filter_str: str) -> None:
        nonlocal cur, counter
        out = f"[v{counter}]"
        counter += 1
        filter_parts.append(f"{cur}{filter_str}{out}")
        cur = out

    if transform.get("blur_background"):
        filter_parts.append(f"{cur}split=2[bs][fs]")
        filter_parts.append(
            f"[bs]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},gblur=sigma=25[bg]")
        filter_parts.append(
            f"[fs]scale={width}:{height}:force_original_aspect_ratio=decrease[fg]")
        filter_parts.append(f"[bg][fg]overlay=(W-w)/2:(H-h)/2[v{counter}]")
        cur = f"[v{counter}]"
        counter += 1
    elif transform.get("fit") == "cover" or transform.get("cover"):
        link(f"scale={width}:{height}:force_original_aspect_ratio=increase")
        link(f"crop={width}:{height}")
    else:
        link(f"scale={width}:{height}:force_original_aspect_ratio=decrease")
        link(f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2")

    link("format=yuv420p")

    kb = transform.get("ken_burns") or {}
    if kb.get("enabled"):
        zs = max(1.0, float(kb.get("zoom_start", 1.0)))
        ze = max(1.0, float(kb.get("zoom_end", 1.15)))
        zx = f"{zs} + ({ze} - {zs}) * t / {duration}"
        px = max(0.0, min(1.0, float(kb.get("pan_x", 0.5))))
        py = max(0.0, min(1.0, float(kb.get("pan_y", 0.5))))
        link(f"scale=iw*({zx}):ih*({zx}):eval=frame")
        link(
            f"crop={width}:{height}:"
            f"({width}*({zx}) - {width})/2 + ({width}*({zx}) - {width})*{px}:"
            f"({height}*({zx}) - {height})/2 + ({height}*({zx}) - {height})*{py}"
        )
    else:
        z = float(transform.get("zoom", 1))
        if z != 1:
            link(f"scale=iw*{z}:ih*{z}")
            link(f"crop=iw/{z}:ih/{z}")

    if transform.get("rotate"):
        degrees = float(transform["rotate"])
        link(f"rotate={degrees}*PI/180:fillcolor=black@0")
    if transform.get("flip") == "horizontal":
        link("hflip")
    elif transform.get("flip") == "vertical":
        link("vflip")

    grade = plan.get("color_grade") or scene.get("color_grade") or {}
    eq_parts = []
    if grade.get("contrast") is not None:
        eq_parts.append(f"contrast={grade['contrast']}")
    if grade.get("saturation") is not None:
        eq_parts.append(f"saturation={grade['saturation']}")
    if grade.get("brightness") is not None:
        eq_parts.append(f"brightness={grade['brightness']}")
    if grade.get("gamma") is not None:
        eq_parts.append(f"gamma={grade['gamma']}")
    if eq_parts:
        link(f"eq={':'.join(eq_parts)}")
    if grade.get("vignette") is not None:
        link(f"vignette=PI/{grade['vignette']}")

    fade_in = float(transform.get("fade_in", 0))
    fade_out = float(transform.get("fade_out", 0))
    if fade_in > 0:
        link(f"fade=t=in:st=0:d={fade_in}")
    if fade_out > 0:
        start = max(0.0, duration - fade_out)
        link(f"fade=t=out:st={start}:d={fade_out}")

    text = scene.get("text")
    if text:
        wrap_width = int(transform.get("text_wrap_width", 40))
        wrapped_text = "\n".join(textwrap.wrap(str(text), width=wrap_width))
        font_file = transform.get("text_font") or plan.get("font_file")
        if not font_file:
            font_file = DEFAULT_HINDI_FONT if plan.get("language") == "hi" else DEFAULT_ENGLISH_FONT
        font_file = Path(font_file)
        color = transform.get("text_color", TEXT_COLORS[(index - 1) % len(TEXT_COLORS)])
        size = int(transform.get("text_size", max(28, width // 24)))
        align = transform.get("text_align", "center")
        position = transform.get("text_position", "center")
        tfi = float(transform.get("text_fade_in", 0))
        tfo = float(transform.get("text_fade_out", 0))
        if ffmpeg_has_drawtext():
            text_file = workdir / f"scene-{index:03d}.txt"
            text_file.write_text(wrapped_text, encoding="utf-8")
            font_option = f":fontfile='{font_file}'" if font_file.exists() else ""
            pad = int(transform.get("text_padding", 24))
            bg_opacity = max(0.0, min(1.0, float(transform.get("text_bg_opacity", 0.45))))
            shadow = bool(transform.get("text_shadow", True))

            alpha_parts = []
            if tfi > 0:
                alpha_parts.append(f"if(lt(t,{tfi}),t/{tfi},1)")
            if tfo > 0:
                alpha_start = max(0.0, duration - tfo)
                alpha_parts.append(f"if(gt(t,{alpha_start}),({duration}-t)/{tfo},1)")
            alpha_expr = "*".join(alpha_parts) if alpha_parts else "1"

            if position == "center":
                x_expr = "(w-text_w)/2"
                y_expr = "(h-text_h)/2"
            elif position == "lower_third":
                x_expr = "(w-text_w)/2"
                y_expr = "h*0.78"
            elif position == "bottom":
                x_expr = "(w-text_w)/2"
                y_expr = f"h-text_h-{pad}"
            elif position == "top":
                x_expr = "(w-text_w)/2"
                y_expr = str(pad)
            else:
                x_expr = str(transform.get("text_x", "(w-text_w)/2"))
                y_expr = str(transform.get("text_y", "(h-text_h)/2"))
            if align == "right":
                x_expr = f"w-text_w-{pad}"
            elif align == "left":
                x_expr = str(pad)

            shadow_part = ":shadowcolor=black@0.8:shadowx=2:shadowy=2" if shadow else ""
            out = f"[v{counter}]"
            counter += 1
            filter_parts.append(
                f"{cur}drawtext=textfile='{text_file}':expansion=none{font_option}:fontcolor={color}:"
                f"fontsize={size}:alpha='{alpha_expr}'{shadow_part}:x={x_expr}:y={y_expr}:"
                f"box=1:boxcolor=black@{bg_opacity}:boxborderw={pad}{out}"
            )
            cur = out
        else:
            text_image = workdir / f"scene-{index:03d}-text.png"
            create_text_overlay(
                wrapped_text, text_image, width, height, font_file,
                size, color, align, position, transform,
            )
            text_input_index = input_args.count("-i")
            input_args.extend(["-loop", "1", "-t", str(duration), "-i", str(text_image)])

            text_filters = [f"[{text_input_index}:v]format=rgba"]
            if tfi > 0:
                text_filters.append(f"fade=t=in:st=0:d={tfi}:alpha=1")
            if tfo > 0:
                text_filters.append(
                    f"fade=t=out:st={max(0.0, duration - tfo)}:d={tfo}:alpha=1"
                )
            filter_parts.append(f"{','.join(text_filters)}[text_overlay]")

            out = f"[v{counter}]"
            counter += 1
            filter_parts.append(
                f"{cur}[text_overlay]overlay=0:0:shortest=1:format=auto{out}"
            )
            cur = out

    filter_graph = ";".join(filter_parts)

    # Use filter_complex for image rotation or a separate text-overlay input.
    if len(input_args) > 2 and "-loop" in input_args:
        # Multiple image inputs for rotation - use filter_complex
        # cur holds the final output label (e.g. [v9])
        command = [
            binary("ffmpeg"), "-y", *input_args, "-t", str(duration),
            "-filter_complex", filter_graph,
            "-map", cur,
            "-r", str(fps),
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", str(output),
        ]
    else:
        command = [
            binary("ffmpeg"), "-y", *input_args, "-t", str(duration),
            "-vf", filter_graph, "-r", str(fps),
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", str(output),
        ]
    run(command)
    return output


def build_xfade(scenes: list[Path], durations: list[float], plan: dict) -> tuple[str, str]:
    transitions = plan.get("transitions") or []
    n = len(scenes)
    if n == 1:
        return "", "[0:v]"
    parts = []
    cur = "[0:v]"
    counter = 0
    total = durations[0]
    for i in range(1, n):
        tr = transitions[i - 1] if i - 1 < len(transitions) else {}
        ttype = tr.get("type", "fade")
        td = float(tr.get("duration", 0.5))
        if td <= 0:
            td = 0.01
        td = min(td, durations[i - 1] * 0.9, durations[i] * 0.9)
        if td <= 0:
            td = 0.01
        offset = total - td
        out = f"[v{counter}]"
        counter += 1
        parts.append(f"{cur}[{i}:v]xfade=transition={ttype}:duration={td}:offset={offset}{out}")
        cur = out
        total = total + durations[i] - td
    return ";".join(parts), cur


def ensure_torch_interpreter() -> None:
    """Re-exec this script with a Python interpreter that has torch installed.

    Voice cloning requires torch + TTS, which may live in a different
    interpreter than the one used to launch this script (e.g. pyenv vs
    system python3). If torch is missing, find an interpreter that has it
    and replace the current process with it.
    """
    try:
        import torch  # noqa: F401
        return
    except ImportError:
        pass

    candidates = []
    for name in ("python", "python3"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    pyenv_python = Path.home() / ".pyenv/shims/python"
    if pyenv_python.exists():
        candidates.append(str(pyenv_python))

    current = os.path.realpath(sys.executable)
    seen = set()
    for candidate in candidates:
        real = os.path.realpath(candidate)
        if real in seen or real == current:
            continue
        seen.add(real)
        try:
            probe = subprocess.run(
                [candidate, "-c", "import torch"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            continue
        if probe.returncode == 0:
            print(f"Re-launching with torch-enabled interpreter: {candidate}")
            os.execv(candidate, [candidate, str(Path(__file__).resolve()), *sys.argv[1:]])

    raise RuntimeError(
        "Voice cloning requires torch + TTS. Install them, or run this script "
        "with the Python interpreter that has torch (e.g. `python ...`)."
    )


def split_text_for_xtts(text: str, max_chars: int = 240) -> list[str]:
    """Split text into chunks small enough for XTTS v2.

    XTTS warns/truncates above ~250 characters per call and enforces a hard
    limit of 400 tokens. Devanagari (Hindi) is ~1.5 chars/token, so a 240-char
    cap stays under both limits for every language.
    """
    words = text.split()
    if not words:
        return [text]

    chunks: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
        while len(word) > max_chars:
            chunks.append(word[:max_chars])
            word = word[max_chars:]
        current = word
    if current:
        chunks.append(current)
    return chunks or [text]


def clone_and_concat(cloner, text: str, speaker_wav: Path, language: str,
                     output_path: Path, workdir: Path) -> Path:
    """Synthesize long text with a cloned voice by chunking and concatenating."""
    chunks = split_text_for_xtts(text)
    if len(chunks) == 1:
        cloner.clone_voice(text=chunks[0], speaker_wav=speaker_wav,
                           output_path=output_path, language=language)
        return output_path

    print(f"Splitting text into {len(chunks)} chunks for XTTS...")
    part_paths: list[Path] = []
    for index, chunk in enumerate(chunks, start=1):
        part = workdir / f"voice-part-{index:03d}.wav"
        print(f"  Synthesizing chunk {index}/{len(chunks)}...")
        cloner.clone_voice(text=chunk, speaker_wav=speaker_wav,
                           output_path=part, language=language)
        part_paths.append(part)

    with wave.open(str(part_paths[0]), "rb") as first:
        params = first.getparams()
    with wave.open(str(output_path), "wb") as out:
        out.setparams(params)
        for part in part_paths:
            with wave.open(str(part), "rb") as reader:
                out.writeframes(reader.readframes(reader.getnframes()))
    print(f"Combined cloned voice: {output_path}")
    return output_path


def render(plan_path: Path) -> Path:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    validate_plan(plan)
    require_binary("ffmpeg")
    ffmpeg = binary("ffmpeg")

    output = ROOT / plan["output"]
    output.parent.mkdir(parents=True, exist_ok=True)

    sync_mode = plan.get("sync_mode", "global")
    width, height, fps = int(plan["width"]), int(plan["height"]), int(plan["fps"])
    
    if sync_mode == "per_scene":
        # Voice-driven: generate TTS per scene, use TTS duration as scene duration
        # We'll generate TTS in the main processing loop
        durations = []
    else:
        durations = [float(scene["duration"]) for scene in plan["scenes"]]
    total_duration = sum(durations)

    audio_path = None
    subtitle_path = None
    scene_audio_files = []

    if sync_mode != "per_scene":
        # Original global voice_text logic
        voice_text = (plan.get("voice_text") or plan.get("script")) if plan.get("render_voice", True) else None
        if voice_text:
            voice_output = ROOT / plan.get("voice_output", "output/generated-voice.mp3")
            voice_output.parent.mkdir(parents=True, exist_ok=True)
            engine = plan.get("voice_engine", "clone")
            if engine == "clone":
                # Generate speech with the user's cloned voice (Coqui XTTS v2)
                ensure_torch_interpreter()
                if str(ROOT) not in sys.path:
                    sys.path.insert(0, str(ROOT))
                from generate_video import VoiceCloner
                voice_output = voice_output.with_suffix(".wav")
                voice_sample = Path(plan.get("voice_sample", "output/myvoice.wav"))
                if not voice_sample.is_absolute():
                    voice_sample = ROOT / voice_sample
                language = plan.get("voice_language") or plan.get("language", "en")
                cloner = VoiceCloner()
                with tempfile.TemporaryDirectory(prefix="xtts-parts-") as parts_dir:
                    clone_and_concat(cloner, str(voice_text), voice_sample,
                                     language, voice_output, Path(parts_dir))
            else:
                voice = plan.get("voice", "en-IN-PrabhatNeural")
                rate = plan.get("voice_rate", "+0%")
                if voice_output.suffix.lower() not in {".mp3", ".wav", ".m4a"}:
                    voice_output = voice_output.with_suffix(".mp3")
                show_subtitles = plan.get("show_subtitles", True)
                if show_subtitles:
                    subtitle_path = ROOT / plan.get("voice_subtitles", "output/generated-voice.vtt")
                    run([sys.executable, "-m", "edge_tts", "--text", str(voice_text),
                         "--voice", voice, "--rate", rate, "--write-media", str(voice_output),
                         "--write-subtitles", str(subtitle_path)])
                else:
                    subtitle_path = None
                    run([sys.executable, "-m", "edge_tts", "--text", str(voice_text),
                         "--voice", voice, "--rate", rate, "--write-media", str(voice_output)])
            audio_path = voice_output
        elif plan.get("audio"):
            audio_path = ROOT / plan["audio"]
            if not audio_path.exists():
                raise FileNotFoundError(f"Audio file does not exist: {audio_path}")

    music_path = None
    if plan.get("music"):
        music_path = ROOT / plan["music"]
        if not music_path.exists():
            raise FileNotFoundError(f"Music file does not exist: {music_path}")

    music_volume = float(plan.get("music_volume", 0.15))
    music_loop = bool(plan.get("music_loop", True))
    audio_fade_in = float(plan.get("audio_fade_in", 0.5))
    audio_fade_out = float(plan.get("audio_fade_out", 0.5))
    voice_speed = float(plan.get("voice_speed", 1.2))  # 1.0 = normal, 1.2 = 20% faster

    with tempfile.TemporaryDirectory(prefix="aivideos-") as temporary:
        workdir = Path(temporary)
        
        # Generate per-scene TTS if sync_mode is per_scene
        if sync_mode == "per_scene":
            voice = plan.get("voice", "en-IN-PrabhatNeural")
            rate = plan.get("voice_rate", "+0%")
            ffprobe = binary("ffprobe") if (ROOT / "bin" / "ffprobe").exists() or shutil.which("ffprobe") else binary("ffmpeg")
            
            for i, scene in enumerate(plan["scenes"], 1):
                voice_text = scene.get("voice_text")
                if not voice_text:
                    continue
                
                voice_output = workdir / f"scene-{i:03d}-voice.mp3"
                run([sys.executable, "-m", "edge_tts", "--text", str(voice_text),
                     "--voice", voice, "--rate", rate, "--write-media", str(voice_output)])
                
                # Get duration using ffprobe
                result = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=noprint_wrappers=1:nokey=1", str(voice_output)],
                             capture_output=True, text=True, check=True)
                duration = float(result.stdout.strip())
                
                scene_audio_files.append((voice_output, duration))
                # Update scene duration to match voice
                scene["duration"] = duration
            
            # Recalculate durations and total_duration
            durations = [float(scene["duration"]) for scene in plan["scenes"]]
            total_duration = sum(durations)
            
            # Set audio_path to list of scene audio files for concat
            audio_path = [af for af, _ in scene_audio_files]
        
        scenes = [render_scene(scene, i, plan, workdir) for i, scene in enumerate(plan["scenes"], 1)]

        inputs = []
        for scene_file in scenes:
            inputs.extend(["-i", str(scene_file)])

        voice_index = None
        music_index = None
        input_count = len(scenes)
        
        # Handle per-scene audio (list) vs single audio file
        if isinstance(audio_path, list):
            # Per-scene audio: add each as separate input
            for af in audio_path:
                inputs.extend(["-i", str(af)])
            voice_index = input_count
            input_count += len(audio_path)
        elif audio_path:
            inputs.extend(["-i", str(audio_path)])
            voice_index = input_count
            input_count += 1
        if music_path:
            if music_loop:
                inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])
            else:
                inputs.extend(["-i", str(music_path)])
            music_index = input_count
            input_count += 1

        transition_filter, v_label = build_xfade(scenes, durations, plan)

        filter_complex_parts = []
        video_filter_label = None
        if transition_filter:
            filter_complex_parts.append(transition_filter)
            video_filter_label = v_label

        if subtitle_path and subtitle_path.exists():
            subtitle_filter = f"subtitles='{subtitle_path}'"
            if video_filter_label:
                filter_complex_parts.append(f"{video_filter_label}{subtitle_filter}[vout]")
                video_filter_label = "[vout]"
            else:
                filter_complex_parts.append(f"[0:v]{subtitle_filter}[vout]")
                video_filter_label = "[vout]"

        a_filters = []
        a_labels = []
        
        sync_mode = plan.get("sync_mode", "global")
        
        if sync_mode == "per_scene" and isinstance(audio_path, list):
            # Per-scene audio: concatenate all scene audio files
            # Each scene audio is at its own input index starting from voice_index
            num_scenes = len(audio_path)
            for i in range(num_scenes):
                a_filters.append(f"[{voice_index + i}:a]loudnorm=I=-16:TP=-1.5:LRA=11[a{i}]")
                a_labels.append(f"[a{i}]")
            # Concat all scene audio
            af = ";".join(a_filters) + ";" + "".join(a_labels)
            af += f"concat=n={num_scenes}:v=0:a=1[a]"
            if audio_fade_in > 0:
                af += f";[a]afade=t=in:st=0:d={audio_fade_in}[a]"
            if audio_fade_out > 0:
                af += f";[a]afade=t=out:st={total_duration - audio_fade_out}:d={audio_fade_out}[a]"
            filter_complex_parts.append(af)
            a_out_label = "[a]"
        elif voice_index is not None:
            # Original global audio logic
            speed = voice_speed
            tempo_filters = []
            remaining = speed
            while remaining > 2.0:
                tempo_filters.append("atempo=2.0")
                remaining /= 2.0
            while remaining < 0.5:
                tempo_filters.append("atempo=0.5")
                remaining *= 2.0
            if remaining != 1.0:
                tempo_filters.append(f"atempo={remaining:.3f}")
            tempo_chain = ",".join(tempo_filters) if tempo_filters else ""
            voice_filter = f"[{voice_index}:a]loudnorm=I=-16:TP=-1.5:LRA=11"
            if tempo_chain:
                voice_filter += f",{tempo_chain}"
            voice_filter += "[v]"
            a_filters.append(voice_filter)
            a_labels.append("[v]")
            if music_index is not None:
                a_filters.append(f"[{music_index}:a]volume={music_volume}[m]")
                a_labels.append("[m]")
            a_out_label = None
            if a_labels:
                af = ";".join(a_filters) + ";" + "".join(a_labels)
                af += f"amix=inputs={len(a_labels)}:duration=longest[a]"
                if audio_fade_in > 0:
                    af += f";[a]afade=t=in:st=0:d={audio_fade_in}[a]"
                if audio_fade_out > 0:
                    af += f";[a]afade=t=out:st={total_duration - audio_fade_out}:d={audio_fade_out}[a]"
                filter_complex_parts.append(af)
                a_out_label = "[a]"
        elif music_index is not None:
            a_filters.append(f"[{music_index}:a]volume={music_volume}[a]")
            if audio_fade_in > 0:
                a_filters.append(f";[a]afade=t=in:st=0:d={audio_fade_in}[a]")
            if audio_fade_out > 0:
                a_filters.append(f";[a]afade=t=out:st={total_duration - audio_fade_out}:d={audio_fade_out}[a]")
            filter_complex_parts.append(";".join(a_filters))
            a_out_label = "[a]"

        preset = plan.get("encoding_preset", "medium")
        crf = int(plan.get("crf", 20))

        command = [binary("ffmpeg"), "-y", *inputs]
        if filter_complex_parts:
            command.extend(["-filter_complex", ";".join(filter_complex_parts)])

        if video_filter_label:
            command.extend(["-map", video_filter_label,
                            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                            "-profile:v", "high", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart"])
        else:
            command.extend(["-map", "0:v:0", "-c:v", "copy", "-movflags", "+faststart"])

        if a_out_label:
            extend_last = plan.get("extend_last_scene", False)
            if extend_last:
                # Don't use -shortest, let video hold last frame until audio ends
                command.extend(["-map", a_out_label, "-c:a", "aac", "-b:a", "192k",
                                "-ar", "48000"])
            else:
                command.extend(["-map", a_out_label, "-c:a", "aac", "-b:a", "192k",
                                "-ar", "48000", "-shortest"])
        else:
            command.append("-an")

        command.append(str(output))
        run(command)

    ffprobe = binary("ffprobe") if (ROOT / "bin" / "ffprobe").exists() or shutil.which("ffprobe") else ffmpeg
    if ffprobe is ffmpeg:
        run([ffmpeg, "-v", "error", "-i", str(output), "-f", "null", "-"])
    else:
        run([ffprobe, "-v", "error", "-show_entries", "format=duration,size",
             "-of", "default=noprint_wrappers=1", str(output)])
    print(f"\nCreated: {output}")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a professional FFmpeg video plan")
    parser.add_argument("plan", type=Path, help="Path to a JSON video plan")
    args = parser.parse_args()
    try:
        render(args.plan)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
