# AutoCreator

Open-source, local-first video editing automation for content creators. The first target is Instagram Reels.

## Tutorial-to-English-post workflow

AutoCreator now includes an optional workflow that turns an authorized tutorial video into a detailed English Instagram post. It accepts a local video or an accessible URL, transcribes speech locally with faster-whisper, and asks a local Ollama model to produce a step-by-step post that preserves all distinct points in source order. Unclear terms are flagged for verification, and the draft includes attribution and a coverage checklist.

Install the optional dependencies and pull a local model:

```bash
pip install faster-whisper yt-dlp
ollama pull llama3.2:3b
```

Run it with a local video:

```bash
python scripts/hack_to_post.py "/path/to/tutorial.mp4" --creator "Prasad Tech"
```

Or use a URL only where you are authorized to download/process the media and the platform makes it accessible:

```bash
python scripts/hack_to_post.py "https://example.com/video" --creator "Prasad Tech"
```

Outputs: `output/hack-post/transcript.txt` and `output/hack-post/instagram-post.md`. The workflow does not publish to Instagram. Instagram may block downloads or require login; if so, provide an authorized local video file. Review transcript accuracy, every numbered point, version-specific steps, and all `[VERIFY]` markers before publishing. Do not reuse the creator's video, audio, screenshots, or branding without permission.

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
- Export transcript, captions, scene manifest, ranked moment candidates, hook suggestions, and JSON edit manifest.

## Requirements

- Python 3.11+
- FFmpeg and FFprobe installed and available on PATH

## Install

Create and activate a virtual environment, then install the extras you need:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[ai,vision,ui,dev]"
```

On Windows, activate with `.venv\\Scripts\\activate`.

- `ai` installs faster-whisper. Model files are cached locally; transcription runs on CPU with int8 quantization by default.
- `vision` installs PySceneDetect and OpenCV.
- `captioning` installs Transformers, PyTorch, and Pillow.
- `action` installs PyTorch and TorchVision.

## Existing CLI

Put source video in `input/raw/`. Render with:

```bash
python -m autocreator input/raw/your-video.mp4
```

Transcribe and render captions:

```bash
python -m autocreator input/raw/your-video.mp4 --transcribe
```

Find short-form moments:

```bash
python -m autocreator input/raw/your-video.mp4 --find-moments
```

Create a reviewable edit plan:

```bash
python -m autocreator input/raw/your-video.mp4 --create-edit-plan
```

See the existing CLI help for additional scene detection, visual description, event recognition, and action recognition options.

## Privacy and licensing

Keep raw videos, credentials, model files, and unlicensed music out of Git. Use media you own or have permission to process. The new tutorial-to-post workflow is local-first and does not publish automatically. All generated instructions require human review before posting.
