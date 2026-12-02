# AutoCreator

Open-source, local-first video editing automation for content creators. The first target is Instagram Reels.

## Current MVP

- Probe and validate a source video with FFprobe.
- Render a vertical 9:16 MP4 using FFmpeg.
- Optionally burn in an SRT subtitle file.
- Optionally add creator-owned or properly licensed background music.
- **Optional local speech-to-text** with faster-whisper (Whisper models).
- **Optional visual shot-boundary detection** with PySceneDetect.
- Export transcript, timestamped subtitles, scene manifest, caption placeholder, and JSON edit manifest.

Shot-boundary detection finds visual cuts; it does not yet understand what is happening in a scene, rank moments by meaning, or generate hooks. Those semantic AI features remain on the roadmap.

## Requirements

- Python 3.11+
- FFmpeg and FFprobe installed and available on PATH

## Install

Create and activate a virtual environment, then install the extras you need:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[ai,vision,dev]"
```

On Windows, activate with `.venv\\Scripts\\activate`.

- `ai` installs faster-whisper. The first transcription run downloads the selected model; model files are cached locally. Transcription runs on CPU with int8 quantization by default. No audio is sent to a hosted transcription API.
- `vision` installs PySceneDetect and OpenCV for visual shot-boundary detection.

## Run

Put your source video in `input/raw/`. Optional assets:

- `input/subtitles/captions.srt` (existing subtitles)
- `input/music/background.mp3` (only music you own or are licensed to use)

Render without AI processing:

```bash
python -m autocreator input/raw/your-video.mp4
```

Transcribe locally, generate subtitles, burn them into the Reel, and render:

```bash
python -m autocreator input/raw/your-video.mp4 --transcribe
```

Detect visual shot boundaries and save a scene manifest:

```bash
python -m autocreator input/raw/your-video.mp4 --detect-scenes
```

Run both features together:

```bash
python -m autocreator input/raw/your-video.mp4 --transcribe --detect-scenes
```

Adjust cut sensitivity (lower values detect more cuts):

```bash
python -m autocreator input/raw/your-video.mp4 --detect-scenes --scene-threshold 22
```

Whisper model sizes: `tiny`, `base`, `small`, `medium`, and `large-v3`. Larger models generally improve accuracy but require more time and memory. Start with `base` on a typical CPU.

Outputs are written to `output/`:

- `final-video.mp4`
- `transcript.txt` and `captions.srt` (when `--transcribe` is used)
- `scenes.json` (when `--detect-scenes` is used)
- `caption.txt`
- `edit-plan.json`

An explicitly supplied `--subtitles` file takes precedence over generated subtitles for rendering.

## Docker

The default image contains FFmpeg and the rendering app. To use transcription or scene detection in Docker, install the corresponding optional extras in the image; model files for Whisper are downloaded and cached at runtime.

## Project direction

1. Reliable local rendering pipeline.
2. Speech transcription and timestamped subtitles.
3. Visual shot-boundary detection.
4. Semantic scene understanding and moment ranking.
5. Hook and story-structure suggestions.
6. Automatic pacing, cuts, and music ducking.
7. Creator style profiles and export presets for more platforms.

Large raw videos should be processed by a local worker or dedicated storage-backed service rather than committed to Git or pushed through GitHub Actions.

## Privacy and licensing

Transcription and scene detection run locally after dependencies and models are installed. Do not commit raw personal videos, credentials, model files, or unlicensed music. Use assets you own or have permission to use. See `.gitignore`.

## Contributing

Issues and pull requests are welcome. Add tests for new behavior and keep video assets out of the repository.
