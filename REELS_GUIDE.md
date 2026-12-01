# Reels / Shorts Creation Guide

Step-by-step guide to produce vertical (9:16) short videos for **YouTube Shorts**
and **Instagram Reels** using this project. Videos render in **1080×1920** with
your **cloned voice** (Coqui XTTS v2).

---

## Prerequisites (one-time)

```bash
# Use the Python that has torch + TTS installed (pyenv in this project)
python -c "import torch, TTS; print('ok')"

# Clone the voice sample from your recording (m4a -> wav, mono 24 kHz)
afconvert -f WAVE -d LEI16@24000 -c 1 output/myvoice.m4a output/myvoice.wav
```

If `import torch` fails with `python3`, use `python` instead. The renderer will
auto-switch to a torch-enabled interpreter when needed.

---

## Step 1 — Start from the reels plan

A ready vertical plan lives at `plans/reels-plan.json` (1080×1920, ~80s, 6
scenes, Hindi narration with your cloned voice).

To make your own, copy it and edit:

```bash
cp plans/reels-plan.json plans/my-reel.json
```

Key fields to edit in the plan:

| Field | Purpose |
|-------|---------|
| `width` / `height` | Keep `1080` × `1920` for vertical reels |
| `voice_engine` | `"clone"` (your voice) or `"edge"` (Microsoft neural TTS) |
| `voice_sample` | Reference voice file, default `output/myvoice.wav` |
| `voice_language` | `hi`, `en`, etc. (overrides `language` for cloning) |
| `voice_text` | Full narration script (drives audio length) |
| `scenes[]` | Visual beats; each needs `image`, `video`, or `color` |
| `scenes[].text` | On-screen caption for that scene |
| `scenes[].duration` | Seconds for that scene |
| `output` | Final file path, e.g. `output/reels/reel-001.mp4` |

> Audio length wins: the final video is trimmed to the narration via `-shortest`.
> Keep scene durations roughly equal to how long the narration takes.

---

## Step 2 — (Optional) Fetch background images

Give each scene a relevant image. Scenes use `image_query`; `--apply` writes the
downloaded paths into the plan.

```bash
python3 scripts/fetch_scene_images.py plans/my-reel.json --count 1 --apply
```

Useful flags:

- `--count N` — images per scene (default 1)
- `--min-width 640` — reject small/low-res images
- `--only 2,4` — refetch only specific scene numbers
- `--queries queries.json` — supply per-scene search queries as a JSON array

If you skip this step, scenes fall back to their `color` background and still render.

---

## Step 2b — Use short video backgrounds (optional)

You can use short downloaded clips (e.g. 5 seconds) as moving backgrounds instead
of still images. A 5s clip **automatically loops** to fill any scene length, and is
cropped to fill 9:16 with no black bars.

**Download + prep a 5s clip (vertical, no audio):**
```bash
python3 scripts/download_video.py <direct-video-url> --seconds 5 --out assets/videos/clip1.mp4
```
This trims to 5s, scales/crops to 1080×1920, and strips audio.

**Auto-find a text-free clip per scene (batch, no API key needed):**
```bash
python3 scripts/fetch_scene_videos.py plans/my-reel.json --seconds 5 --apply
```
It searches **Coverr** (keyless, query-relevant stock) per scene (using
`video_query` / `image_query`), picks **text-free** footage, prefers HD, trims to 5s,
and writes `scene["video"]` with `fit: "cover"`. Each scene gets a different clip
matched to its own query (a per-run used-set prevents repeats). Optionally set
`PEXELS_API_KEY` for higher-quality portrait clips (Pexels is tried first when
present). If a source is down, the skill can find direct stock `.mp4` links via
`websearch` (skill step 4b).

**Your own / Creative-Commons YouTube clips:**
```bash
# Single clip
python3 scripts/download_video.py "https://youtu.be/xxx" --seconds 5 --out assets/videos/scene-05.mp4

# Batch per scene (map scene numbers to YouTube URLs)
cat > yt-map.json <<'EOF'
{ "1": "https://youtu.be/aaa", "5": "https://youtu.be/bbb" }
EOF
python3 scripts/fetch_youtube_videos.py plans/my-reel.json --urls yt-map.json --seconds 5 --apply
```
Only use videos **you own** or that are **CC-licensed / explicitly reusable**. YouTube ToS and copyright apply. The scripts use `yt-dlp` (auto-installed with `pip install yt-dlp`).

**Reference it in a scene:**
```json
{
  "video": "assets/videos/clip1.mp4",
  "duration": 12.0,
  "text": "Your caption",
  "transform": { "fit": "cover", "fade_in": 0.4, "fade_out": 0.4 }
}
```

Notes:
- `fit: "cover"` fills the frame (crops edges). Omit it to letterbox (pad) instead,
  or use `"blur_background": true` for a blurred-fill look.
- The clip loops seamlessly under the narration; audio is muted and your cloned
  voice is used.
- Use a direct `.mp4`/`.webm` URL. For stock clips, sites like Pexels/Coverr offer
  direct download links (respect their license).

---

## Step 3 — Render the reel

```bash
python3 scripts/render_video.py plans/my-reel.json
```

What happens:

1. Splits the narration into ≤240-character chunks (XTTS limit).
2. Clones each chunk with your voice and concatenates them.
3. Builds each scene (image / video / color) with captions and transitions.
4. Muxes audio + music (if any) and writes the final vertical video.

Output for the starter plan: `output/reels/reel-001.mp4`.

---

## Step 4 — Verify & publish

```bash
# Quick integrity check (duration, size)
ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 \
  output/reels/reel-001.mp4 2>/dev/null || \
  bin/ffmpeg -v error -i output/reels/reel-001.mp4 -f null -
```

- **YouTube Shorts**: upload `reel-001.mp4` (vertical, ≤3 min). Add `#Shorts`.
- **Instagram Reels**: upload the same file (vertical, ≤90s recommended). Add
  trending audio only if you keep the original voice audible underneath.

Tips:
- Keep reels **15–90s**; 30–60s performs best.
- Put the hook in the first 2–3 seconds.
- Burned-in captions (already added from `scenes[].text`) boost retention.

---

## Quick reference

```bash
# Full run (fetch images + render)
python3 scripts/fetch_scene_images.py plans/my-reel.json --count 1 --apply
python3 scripts/render_video.py plans/my-reel.json

# Render only (uses color fallbacks)
python3 scripts/render_video.py plans/reels-plan.json
```

Troubleshooting:
- `No module named 'torch'` → run with `python` (not `python3`); the renderer
  auto-relaunches with a torch-enabled interpreter for cloning.
- `XTTS can only generate text with a maximum of 400 tokens` → keep each scene's
  narration short; the splitter caps chunks at 240 characters automatically.
- Missing background images → run Step 2, or rely on `color` fallbacks.