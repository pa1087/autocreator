# English Tutorial-to-Post Pipeline

This adds a local workflow to AutoCreator for turning an authorized tutorial recording into a detailed English Instagram post.

## What it does

1. Accepts a local video file, or an accessible video URL through optional yt-dlp.
2. Transcribes the spoken audio locally with faster-whisper and retains timestamps.
3. Sends the transcript to a local Ollama model (default: llama3.2:3b).
4. Produces transcript.txt and instagram-post.md.
5. Requires the draft to preserve every distinct point in source order, flag uncertain terms as [VERIFY], include attribution, and add a coverage checklist.

It does not publish to Instagram and cannot guarantee access to a Reel. Instagram may require login or block third-party downloads. If that happens, provide a video file you are authorized to use. Use this only for content you own or have permission to download and process. The output is an original paraphrase, not a copy of the creator's video/audio.

## Setup

    pip install faster-whisper yt-dlp
    ollama pull llama3.2:3b

FFmpeg/FFprobe should already be installed for AutoCreator. Transcription runs locally; generation is sent only to the local Ollama endpoint.

## Run

    python scripts/hack_to_post.py "/path/to/tutorial.mp4" --creator "Prasad Tech"

Or use an accessible URL where downloading is permitted:

    python scripts/hack_to_post.py "https://example.com/authorized-video" --creator "Prasad Tech"

For another installed local model:

    python scripts/hack_to_post.py "/path/to/tutorial.mp4" --creator "Prasad Tech" --ollama-model qwen2.5:3b

Outputs are written under output/hack-post/ by default. Raw media and generated files should not be committed to Git.

## Quality gate before posting

- Compare the transcript against the original video, especially product names, menu labels, and numbers.
- Check every numbered point and the coverage checklist against the video.
- Verify the hack on the relevant iOS/Android/app version; mark version-dependent steps.
- Keep attribution and do not reuse the creator's video, voice, screenshots, or branding without permission.
- Publishing remains a manual, human-approved step.
