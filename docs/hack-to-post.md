# Reel-to-English Tutorial Pipeline

This workflow builds a source-grounded English Instagram carousel draft from an authorized public Reel.

## What it does

1. Downloads an accessible Reel video with yt-dlp. Instagram may require login or block access.
2. Extracts mono 16 kHz audio with FFmpeg.
3. Samples video frames across the clip and analyzes visible screen text/actions with Qwen2.5-VL.
4. Transcribes Telugu speech with faster-whisper (default: large-v3-turbo).
5. Combines timestamped speech and visual notes to draft five distinct English carousel slides.
6. Saves transcript, visual notes, quality report, and draft as a GitHub Actions artifact.

## Run

Open **Actions → Generate English post from Instagram Reel → Run workflow**. Supply the Reel URL and creator attribution.

The workflow caches Whisper and Ollama model data to reduce repeated setup/download time. First run can still be slow because it downloads models and performs CPU inference.

## Quality and safety

- The transcript is checked for minimum length, segment count, repetition, and unexpected script output.
- The language model is instructed to use only transcript and visible frame evidence; ambiguous items must be marked [VERIFY].
- A successful workflow run means processing completed, not that the tutorial is accurate or ready to publish.
- Review transcript, visual-notes, source-check section, UI labels, and every slide against the original Reel.
- Sparse frame sampling can miss actions between screenshots. Audio cannot reveal purely visual steps the speaker does not describe.
- Do not publish an incomplete or uncertain tutorial. This workflow does not publish to Instagram.

## One-time Instagram publishing setup

Publishing is a separate, explicit step. It requires:
- An eligible Instagram Professional (Business or Creator) account connected to a Facebook Page, with Meta's Instagram Content Publishing permissions.
- A valid Meta access token and Instagram professional account ID stored as GitHub Actions secrets, never committed to the repository or pasted into chat.
- A publicly reachable image URL for each media item. Meta must be able to fetch the media URL.
- A human-reviewed final caption and creative.

The current workflow deliberately stops at a draft. Do not enable unattended publishing until the first output has been reviewed and the publishing integration has been tested with explicit approval.
