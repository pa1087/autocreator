# AutoCreator

Open-source, local-first video editing automation for content creators. The first target is Instagram Reels.

## Current MVP

- Probe and validate a source video with FFprobe.
- Render a vertical 9:16 MP4 using FFmpeg.
- Optionally burn in an SRT subtitle file.
- Optionally add creator-owned or properly licensed background music.
- **Optional local speech-to-text** with faster-whisper (Whisper models).
- Export a transcript, timestamped SRT subtitles, caption placeholder, and JSON edit manifest.

Automatic semantic scene selection, AI hook generation, and intelligent storytelling are still roadmap items.

## Requirements

- Python 3.11+
- FFmpeg and FFprobe installed and available on PATH

## Install

Create and activate a virtual environment, then install the project:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[ai,dev]"
```

On Windows, activate with `.venv\\Scripts\\activate`.

The `ai` extra installs faster-whisper. The first transcription run downloads the selected model; model files are cached locally. Transcription runs on CPU with int8 quantization by default. No audio is sent to a hosted transcription API.

## Run

Put your source video in `input/raw/`. Optional assets:

- `input/subtitles/captions.srt` (existing subtitles)
- `input/music/background.mp3` (only music you own or are licensed to use)

Render without transcription:

```bash
python -m autocreator input/raw/your-video.mp4
```

Transcribe locally, generate subtitles, burn them into the Reel, and render:

```bash
python -m autocreator input/raw/your-video.mp4 --transcribe
```

Choose a different Whisper model:

```bash
python -m autocreator input/raw/your-video.mp4 --transcribe --whisper-model small
```

Available model sizes: `tiny`, `base`, `small`, `medium`, and `large-v3`. Larger models generally improve accuracy but require more time and memory. Start with `base` on a typical CPU.

Outputs are written to `output/`:

- `final-video.mp4`
- `transcript.txt` (when `--transcribe` is used)
- `captions.srt` (when `--transcribe` is used)
- `caption.txt`
- `edit-plan.json`

An explicitly supplied `--subtitles` file takes precedence over generated subtitles for rendering.

## Docker

The default image contains FFmpeg and the rendering app. To use transcription, install the AI extra in the image build or create a dedicated AI-enabled image; the model will be downloaded and cached at runtime.

## Project direction

1. Reliable local rendering pipeline.
2. Speech transcription and timestamped subtitles.
3. Scene and moment analysis.
4. Hook and story-structure suggestions.
5. Automatic pacing, cuts, and music ducking.
6. Creator style profiles and export presets for more platforms.

Large raw videos should be processed by a local worker or dedicated storage-backed service rather than committed to Git or pushed through GitHub Actions.

## Privacy and licensing

Transcription runs locally after model download. Do not commit raw personal videos, credentials, model files, or unlicensed music. Use assets you own or have permission to use. See `.gitignore`.

## Contributing

Issues and pull requests are welcome. Add tests for new behavior and keep video assets out of the repository.
