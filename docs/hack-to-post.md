# English Tutorial-to-Post Pipeline

This local workflow extracts only the audio from an authorized tutorial recording, transcribes the spoken explanation, and turns it into a detailed English Instagram post.

## What it does

1. Accepts a local video/audio file or an accessible media URL.
2. Extracts/downloads only the audio track (no video download for URL inputs).
3. Converts audio to mono 16 kHz WAV with FFmpeg.
4. Transcribes speech locally with faster-whisper and retains timestamps.
5. Sends the transcript to a local Ollama model (default: llama3.2:3b).
6. Produces transcript.txt and instagram-post.md.
7. Preserves distinct points in source order, flags uncertain terms as [VERIFY], includes attribution and a coverage checklist.

It does not publish to Instagram. Instagram may require login or block third-party audio extraction. If that happens, provide an audio file or a local video file you are authorized to process. Use only media you own or have permission to download/process. The output is an original paraphrase, not a copy of the creator's video/audio.

## Setup

    pip install faster-whisper yt-dlp
    # Install FFmpeg and make sure it is on PATH.
    ollama pull llama3.2:3b

## Run

    python scripts/hack_to_post.py "/path/to/tutorial.mp4" --creator "Prasad Tech"

Or use an accessible URL where audio extraction is permitted:

    python scripts/hack_to_post.py "https://example.com/authorized-video" --creator "Prasad Tech"

For an audio file:

    python scripts/hack_to_post.py "/path/to/tutorial-audio.mp3" --creator "Prasad Tech"

For another installed local model:

    python scripts/hack_to_post.py "/path/to/tutorial.mp4" --creator "Prasad Tech" --ollama-model qwen2.5:3b

Outputs are written under output/hack-post/ by default. Raw media and generated files should not be committed to Git.

## Quality gate before posting

- Compare the transcript against the original audio, especially product names, menu labels, and numbers.
- Check every numbered point and the coverage checklist against the source.
- Verify the hack on the relevant iOS/Android/app version; audio cannot reveal purely visual steps the speaker never describes.
- Keep attribution and do not reuse the creator's video, voice, screenshots, or branding without permission.
- Publishing remains a manual, human-approved step.
