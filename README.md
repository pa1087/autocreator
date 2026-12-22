# AutoCreator

Open-source, local-first video editing automation for content creators. The first target is Instagram Reels.

## Audio-to-English-post workflow

The tutorial workflow extracts only the audio track, transcribes speech locally with faster-whisper, and asks a local Ollama model to create a detailed English Instagram post. It preserves distinct spoken points in source order, flags uncertain terms for verification, includes creator attribution, and adds a coverage checklist. It does not need to download the video stream for URL inputs.

Install dependencies and pull a local model:

```bash
pip install faster-whisper yt-dlp
ollama pull llama3.2:3b
```

FFmpeg must be installed and available on PATH. Run with a local video, audio file, or accessible media URL:

```bash
python scripts/hack_to_post.py "/path/to/tutorial.mp4" --creator "Prasad Tech"
python scripts/hack_to_post.py "/path/to/tutorial-audio.mp3" --creator "Prasad Tech"
python scripts/hack_to_post.py "https://example.com/video" --creator "Prasad Tech"
```

Outputs: `output/hack-post/transcript.txt` and `output/hack-post/instagram-post.md`. URL extraction can fail if a platform requires authentication or blocks access; use an authorized local audio/video file in that case. Audio-only analysis cannot identify visual steps that are never spoken. Review transcript accuracy, every numbered point, version-specific steps, and all `[VERIFY]` markers before publishing. Do not reuse the creator's video, audio, screenshots, or branding without permission.

Full instructions: [docs/hack-to-post.md](docs/hack-to-post.md).

## Existing video editing MVP

- Probe and validate a source video with FFprobe.
- Render a vertical 9:16 MP4 using FFmpeg.
- Burn synchronized SRT captions into the video using local Pillow image overlays.
- Optionally add creator-owned or properly licensed background music.
- Optional local speech-to-text with faster-whisper.
- Optional visual shot-boundary detection with PySceneDetect.
- Heuristic best-moment ranking and local hook/story drafts.
- Optional multi-frame visual timelines, semantic frame event tagging, and temporal action recognition.

## Requirements

- Python 3.11+
- FFmpeg and FFprobe installed and available on PATH

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[ai,vision,ui,dev]"
```

On Windows, activate with `.venv\\Scripts\\activate`.

## Existing CLI

Put source video in `input/raw/`. Render with `python -m autocreator input/raw/your-video.mp4`; transcribe and render captions with `python -m autocreator input/raw/your-video.mp4 --transcribe`; rank short-form moments with `python -m autocreator input/raw/your-video.mp4 --find-moments`.

## Privacy and licensing

Keep raw media, credentials, model files, and unlicensed music out of Git. Use media you own or have permission to process. The tutorial-to-post workflow is local-first and does not publish automatically. All generated instructions require human review before posting.
