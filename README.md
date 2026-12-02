# AutoCreator

Open-source, local-first video editing automation for content creators. The first target is Instagram Reels.

## Current MVP

This starter project provides a command-line video rendering pipeline:

- Probe and validate a source video with FFprobe.
- Render a vertical 9:16 MP4 using FFmpeg.
- Optionally burn in an SRT subtitle file.
- Optionally add creator-owned or properly licensed background music.
- Export a caption placeholder and a JSON edit manifest.

> This is an initial rendering scaffold. Automatic semantic scene selection, transcription, AI hook generation, and intelligent storytelling are roadmap items, not implemented features yet.

## Requirements

- Python 3.11+
- FFmpeg and FFprobe installed and available on PATH

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate with `.venv\\Scripts\\activate`.

Place your source video in `input/raw/`. Optional assets:

- `input/subtitles/captions.srt`
- `input/music/background.mp3` (only music you own or are licensed to use)

Run:

```bash
python -m autocreator input/raw/your-video.mp4
```

Optional arguments:

```bash
python -m autocreator --help
```

Outputs are written to `output/`:

- `final-video.mp4`
- `caption.txt`
- `edit-plan.json`

## Docker

```bash
docker build -t autocreator .
docker run --rm -v "$PWD/input:/app/input" -v "$PWD/output:/app/output" autocreator input/raw/your-video.mp4
```

## Project direction

1. Reliable local rendering pipeline.
2. Speech transcription and timestamped subtitles.
3. Scene and moment analysis.
4. Hook and story-structure suggestions.
5. Automatic pacing, cuts, and music ducking.
6. Creator style profiles and export presets for more platforms.

Large raw videos should be processed by a local worker or dedicated storage-backed service rather than committed to Git or pushed through GitHub Actions.

## Privacy and licensing

Do not commit raw personal videos, credentials, or unlicensed music. Use assets you own or have permission to use. See `.gitignore`.

## Contributing

Issues and pull requests are welcome. Add tests for new behavior and keep video assets out of the repository.
