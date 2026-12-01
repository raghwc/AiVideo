# AIVideos FFmpeg MVP

This is a small, plan-driven video renderer. A JSON plan describes scenes, and
`scripts/render_video.py` creates an MP4 using the FFmpeg CLI.

## Requirements

Install FFmpeg on macOS with:

```bash
brew install ffmpeg
```

You do not need to install `python@3.15`; the renderer works with the Python
3.14 already installed on this machine. If Homebrew is attempting to compile
Python 3.15 and fails with `This compiler does not have support for efficient
tail calling`, that is a compatibility issue between Python 3.15 and older
macOS/Clang toolchains, not an error in this project. Cancel that install and
install only FFmpeg:

```bash
brew i
which ffmpeg
ffmpeg -version
```

## Render the sample

From the project directory:

```bash
python3 scripts/render_video.py plans/sample.json
open output/sample-video.mp4
```

The sample uses generated color backgrounds, so it does not need image assets.
To use an image, replace a scene's `color` with an `image` path such as
`assets/images/intro.jpg`. Paths are relative to the project directory.

To add music, add this to the plan:

```json
"audio": "assets/audio/music.mp3"
```

The next useful additions are voiceover, subtitles, transitions, and a planner
that converts a natural-language prompt into this JSON format.

## Fetch YouTube popular videos

Create a YouTube Data API key, then set it only in your current shell:

```bash
export YOUTUBE_API_KEY="your-api-key"
python3 -m pip install certifi
python3 scripts/youtube_trends.py --region IN --limit 25
```

The results are saved to `plans/youtube-trends.json`. You can inspect another
region with its two-letter code, for example `US` or `GB`. This fetches public
metadata and links; it does not download or reuse other creators' videos.

## Select a topic and prepare Hindi output

After fetching trends, select a topic interactively:

```bash
python3 scripts/select_topic.py --language hi
```

Or select a rank directly:

```bash
python3 scripts/select_topic.py --topic 1 --language hi
```

This creates `plans/selected-topic.json` with the selected topic, Hindi neural
voice, Hindi font, photo directory, and a research prompt. Add the researched
Hindi script to its `script` field before rendering. The generated file is
already a valid video plan with width, height, FPS, scenes, and output fields.

After selection, the console prints copy-ready commands for the selected topic
and the final video render.

## Generate neural voice

Install the free `edge-tts` Python library, then use a `voice_text` field in a
video plan. The renderer uses an Indian English neural voice by default:

```bash
python3 -m pip install edge-tts
python3 scripts/text_to_voice.py \
  --voice en-IN-PrabhatNeural \
  --text "My name is Raghwendra and I am building AI-driven videos." \
  --output output/voice.mp3
```

The service requires internet access. `edge-tts` is a client for Microsoft
Edge's online text-to-speech service and does not require an API key.

## Test local Ollama

Keep `ollama serve` running in one terminal, then run this from the project:

```bash
python3 scripts/test_ollama.py --model llama3.2:3b
```

This calls the local Ollama API and prints a Hindi video brief using the
project's required content format. No cloud API key is used.

To use the local model response directly in video generation:

```bash
python3 scripts/generate_local_plan.py --model llama3.2:3b
python3 scripts/render_video.py plans/selected-topic.json
```

The first command writes the Hindi brief and narration into
`plans/selected-topic.json`; the second command generates the voice, timed
captions, and final MP4. It also writes the generated YouTube title,
description, and hashtags to `output/selected-topic-description.txt`.
