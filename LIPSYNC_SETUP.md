# Avatar Lip-Sync Setup

This guide uses your avatar video, your voice recording, Wav2Lip, and the
project-local FFmpeg binary.

## Files used

```text
output/avatar.mov
output/myvoice.m4a
bin/ffmpeg
lipsync/Wav2Lip/
```

## 1. Verify FFmpeg

From the project directory:

```bash
cd /Users/raghav/Projects/AIVideos

bin/ffmpeg -version
export PATH="/Users/raghav/Projects/AIVideos/bin:$PATH"
```

## 2. Install Wav2Lip

Run this only if the Wav2Lip directory does not already exist:

```bash
cd /Users/raghav/Projects/AIVideos
git clone https://github.com/Rudrabha/Wav2Lip.git lipsync/Wav2Lip
```

Install Python dependencies:

```bash
cd /Users/raghav/Projects/AIVideos/lipsync/Wav2Lip
python -m pip install gdown
```

The original Wav2Lip requirements are old. Update them for Python 3.10:

```bash
cp requirements.txt requirements.txt.original

sed -i '' \
  -e 's/^librosa==.*/librosa==0.10.2.post1/' \
  -e 's/^numpy==.*/numpy==1.23.5/' \
  -e 's/^opencv-contrib-python>=.*/opencv-contrib-python==4.10.0.84/' \
  -e '/^opencv-python==/d' \
  -e 's/^torch==.*/torch==2.2.2/' \
  -e 's/^torchvision==.*/torchvision==0.17.2/' \
  -e 's/^numba==.*/numba==0.57.1/' \
  requirements.txt

python -m pip install -r requirements.txt
```

## 3. Download the model checkpoint

```bash
mkdir -p checkpoints

python -m gdown \
  "https://drive.google.com/uc?id=15G3U08c8xsCkOQxE38Z2XXDnPcOptNk" \
  -O checkpoints/wav2lip_gan.pth

ls -lh checkpoints/wav2lip_gan.pth
```

## 4. Prepare the voice and avatar video

Your voice is longer than the original avatar video, so loop the avatar video
to match the voice duration.

```bash
cd /Users/raghav/Projects/AIVideos

bin/ffmpeg -y \
  -i output/myvoice.m4a \
  -ac 1 -ar 16000 \
  output/myvoice.wav

bin/ffmpeg -y \
  -stream_loop -1 \
  -i output/avatar.mov \
  -t 12.67 \
  -an -c:v libx264 \
  output/avatar-loop.mp4
```

## 5. Compatibility patches

These patches are already applied in this project checkout.

In `lipsync/Wav2Lip/audio.py`, the mel filter call must use keyword arguments:

```python
return librosa.filters.mel(
    sr=hp.sample_rate,
    n_fft=hp.n_fft,
    n_mels=hp.num_mels,
    fmin=hp.fmin,
    fmax=hp.fmax,
)
```

In `lipsync/Wav2Lip/inference.py`, CPU checkpoint loading should use:

```python
map_location="cpu"
```

## 6. Run improved lip-sync

```bash
cd /Users/raghav/Projects/AIVideos/lipsync/Wav2Lip

python inference.py \
  --checkpoint_path checkpoints/wav2lip_gan.pth \
  --face ../../output/avatar-loop.mp4 \
  --audio ../../output/myvoice.wav \
  --outfile ../../output/avatar-lipsynced.mp4 \
  --pads 0 20 0 0 \
  --resize_factor 1 \
  --nosmooth
```

The output will be:

```text
output/avatar-lipsynced.mp4
```

## 7. Add final styling with the project renderer

After lip-sync completes, use the avatar plan to add captions, fades, zoom,
and final formatting:

```bash
cd /Users/raghav/Projects/AIVideos
python3 scripts/render_video.py plans/avatar-raghwendra.json
```

For the final video, replace the plan's video path with:

```json
"video": "output/avatar-lipsynced.mp4"
```

## Troubleshooting

Check the input files:

```bash
ls -lh output/avatar.mov output/myvoice.m4a output/myvoice.wav
```

Check the model:

```bash
ls -lh /Users/raghav/Projects/AIVideos/lipsync/Wav2Lip/checkpoints/wav2lip_gan.pth
```

If the mouth is misplaced, try:

```bash
--pads 0 30 0 0 --nosmooth
```

If processing is too slow on CPU, reduce the input size before inference:

```bash
cd /Users/raghav/Projects/AIVideos
bin/ffmpeg -y -i output/avatar-loop.mp4 -vf scale=640:-2 -c:v libx264 output/avatar-small.mp4
```

Then use `output/avatar-small.mp4` as the Wav2Lip face input.

The original Wav2Lip release is intended for personal/research use. Check its
license before using it commercially.
