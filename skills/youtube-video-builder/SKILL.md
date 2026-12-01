---
name: youtube-video-builder
description: Build Hindi trend-based videos in the AIVideos project using YouTube trend data, local Ollama research, edge-tts narration, and FFmpeg rendering.
---

# YouTube video builder

Use this skill when the user wants to turn a YouTube trending topic into a narrated video with Hindi text on screen. Work inside the AIVideos project root.

## Workflow

1. Confirm the project root contains `scripts/`, `plans/`, and the project-local `bin/ffmpeg`.
2. Refresh trend data when the user needs current topics:

   ```bash
   python3 scripts/youtube_trends.py --region IN --limit 25
   ```

   Run this as a real terminal command from the AIVideos project root. Do not use an internal/API tool to fetch the trends. The script automatically loads `YOUTUBE_API_KEY` from the project `.env` file, so no `source .env` step is needed. A successful run prints `Saved N videos to .../plans/youtube-trends.json` and lists the fetched topics. Do not invent trend data if the API is unavailable.

   If an internal execution environment reports a DNS or host-resolution error, ask the user to run the same command in their local Terminal and continue only after they provide successful command output.

3. Select a topic and create the initial render plan:

   ```bash
   python3 scripts/select_topic.py --topic N --language hi
   ```

   Replace `N` with the displayed rank. The selected plan is `plans/selected-topic.json`.

4. Generate the detailed Hindi content with the local Ollama server before rendering:

   ```bash
   python3 scripts/generate_local_plan.py --model llama3.2:3b
   ```

   This updates `plans/selected-topic.json` with `content_brief`, `script`, `video_title`, `video_description`, and `hashtags`. The Ollama server must be running at `http://127.0.0.1:11434` and the model must be installed.

5. Render the final video:

   ```bash
   python3 scripts/render_video.py plans/selected-topic.json
   ```

   The output path is defined in the plan, normally under `output/`.

## Content rules

- Use only facts supported by the selected YouTube metadata or supplied sources.
- Treat song, trailer, and film titles as titles; never convert a title into a ritual, event, or factual story without evidence.
- Keep research, opinion, and speculation clearly separated.
- Generate Hindi narration and matching Hindi on-screen text unless the user requests another language.
- Do not copy lyrics, trailer dialogue, or long source passages.
- If Ollama cannot verify a detail, say `उपलब्ध जानकारी में नहीं बताया गया` instead of guessing.
- Keep the ending question in the narration so the video has a clear call to action.

## Ollama troubleshooting

Check the local service and installed models:

```bash
curl http://127.0.0.1:11434/
ollama list
ollama pull llama3.2:3b
```

If `generate_local_plan.py` reports a connection error, start Ollama with `ollama serve` or open the Ollama application. If the response is short or generic, verify that the selected plan contains the correct topic and description, then run the generator again before rendering.

## Important distinction

`render_video.py` does not research topics or call Ollama. Always run `generate_local_plan.py` first when the user expects detailed AI-generated content. Rendering alone uses the script already present in the JSON plan.

## Voice and synchronization

The renderer uses `edge-tts` when the plan has a `voice` and `script`/`voice_text`. It burns subtitles and combines narration with the video. This workflow is text-and-voice synchronization; do not use Wav2Lip unless the user explicitly requests lip movement.
