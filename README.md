# AutoCreator

Open-source, local-first video editing automation for content creators. The first target is Instagram Reels.

## Current MVP

- Probe and validate a source video with FFprobe.
- Render a vertical 9:16 MP4 using FFmpeg.
- Burn synchronized SRT captions into the video using local Pillow image overlays (does not require FFmpeg libass).
- Optionally add creator-owned or properly licensed background music.
- **Optional local speech-to-text** with faster-whisper (Whisper models).
- **Optional visual shot-boundary detection** with PySceneDetect.
- **Heuristic best-moment ranking** using scene-aligned 15–60 second windows and timestamped speech coverage.
- **Local hook and story-structure drafts** generated from the ranked clip transcripts.
- **Optional multi-frame visual timelines** using BLIP captions across each scene plus a coarse frame-difference signal.\n- **Heuristic visual activity intervals** that flag large changes between sampled frames for human review.
- **Optional local semantic frame event tagging** with CLIP zero-shot image classification.
- **Optional temporal action recognition** with TorchVision R3D-18, classifying short sampled video clips.
- Export transcript text, timestamped SRT and JSON segments, scene manifest, ranked moment candidates, hook suggestions, caption placeholder, and JSON edit manifest.

Moment ranking uses duration fit, speech coverage, approximate speech density, and (when supplied) coverage of scenes with visual captions. Visual captions contribute only a small signal; they are not a measure of visual quality or story meaning. Hook drafts use simple transcript templates. Review and edit suggestions before publishing.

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

- `ai` installs faster-whisper. The first transcription run downloads the selected model; model files are cached locally. Transcription runs on CPU with int8 quantization by default. No audio is sent to a hosted transcription API.
- `vision` installs PySceneDetect and OpenCV for visual shot-boundary detection and frame sampling.
- `captioning` installs Transformers, PyTorch, and Pillow for local BLIP image captioning and CLIP-based semantic frame tagging.
- `action` installs PyTorch and TorchVision for local R3D-18 video action classification. The first run downloads pretrained Kinetics-400 weights. The model is downloaded and cached on first use; inference runs on CPU by default.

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

Generate a multi-frame visual timeline per detected scene (install `vision` and `captioning` extras):

```bash
pip install -e ".[vision,captioning]"
python -m autocreator input/raw/your-video.mp4 --describe-scenes
```

This writes `visual-descriptions.json` with several frame captions per scene and a normalized frame-difference score between sampled frames. Increase or decrease the number of samples with `--visual-samples-per-scene 5`. Frame differences are only a coarse change proxy, not action recognition. The pipeline also writes `visual-activity.json`, flagging intervals where sampled frames differ substantially. High scores can reflect camera movement, cuts, lighting, or object movement; they do not identify the action or its cause. Tune the threshold with `--visual-change-threshold 0.10` (range 0–1). To include the visual timeline in moment ranking, run both options together: `--find-moments --describe-scenes`.


Tag sampled frames with local semantic event labels (install `vision` and `captioning` extras):

```bash
pip install -e ".[vision,captioning]"
python -m autocreator input/raw/your-video.mp4 --recognize-events
```

This writes `semantic-events.json` with per-frame candidate labels and scene-level aggregates. CLIP compares each sampled still image with the supplied candidate labels. Customize labels with `--event-labels "a person singing" "a person dancing" "a person speaking to camera"`; choose a different compatible model with `--event-model`. The default model is downloaded and cached on first use; inference runs locally on CPU. Scores are relative to the candidate labels, not calibrated probabilities. This is semantic tagging of still frames, **not temporal action recognition**: it cannot reliably infer motion, sequence, intent, or what happened between sampled frames.


Run temporal action recognition on short video clips (install `vision` and `action` extras):

```bash
pip install -e ".[vision,action]"
python -m autocreator input/raw/your-video.mp4 --recognize-actions
```

This writes `recognized-actions.json` with timestamped clip predictions and scene-level summaries. The default samples one 1-second clip per scene. Increase temporal coverage with `--action-clips-per-scene 3` or adjust the clip duration with `--action-clip-seconds 1.5`. AutoCreator uses TorchVision R3D-18 pretrained on Kinetics-400; the model weights are downloaded and cached on first use and inference runs on CPU. Predictions classify short frame sequences, but can be wrong and are limited by the model's training label set. They are not proof an action occurred; review results before using them to select or publish clips.

Run transcription and shot detection, then rank short-form clip candidates:

```bash
python -m autocreator input/raw/your-video.mp4 --find-moments
```

This creates `transcript.json`, `scenes.json`, `best-moments.json`, and `hook-suggestions.json` in addition to the rendered Reel. The `--find-moments` option automatically runs local Whisper transcription, PySceneDetect, and transcript-based hook/story draft generation.

Create a human-reviewable edit decision list from the same analysis:

```bash
python -m autocreator input/raw/your-video.mp4 --create-edit-plan
```

This also writes `edit-decision-list.json`, selecting up to three high-ranked, non-overlapping source ranges within a 90-second target. Tune the selection with `--edit-plan-clips 4` and `--edit-plan-duration 75`. Add `--recognize-actions` to attach optional R3D-18 action estimates to overlapping scenes (install the `action` extra). The list preserves source timestamps and rationales for review. Use `--auto-edit` to cut and render the selected clips into `final-video.mp4`. Moment scores and action labels are estimates, so review the proposed ranges before publishing.

You can also run transcription and shot detection without ranking:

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
- `transcript.txt`, `captions.srt`, and `transcript.json` (when transcription is used)
- `scenes.json` (when scene detection is used)
- `best-moments.json` and `hook-suggestions.json` (when `--find-moments` is used; visual caption signals are included when combined with `--describe-scenes`)
- `visual-descriptions.json` and `visual-activity.json` (when `--describe-scenes` is used)
- `semantic-events.json` (when `--recognize-events` is used)
- `recognized-actions.json` (when `--recognize-actions` is used)
- `caption.txt`
- `edit-plan.json`

An explicitly supplied `--subtitles` file takes precedence over generated subtitles for rendering.

## Local creator interface

Install the optional UI dependency and start the local app:

```bash
pip install -e ".[ai,vision,ui]"
streamlit run app.py
```

Open the local address printed by Streamlit, upload a source video, choose the clip count and target duration, then create and preview the first-pass Reel. Processing runs locally; the app does not upload your video to a hosted editing service. Optional visual descriptions and action estimates require the `captioning` and `action` extras respectively. The interface supports an optional opening title displayed for the first three seconds. Captions are rendered locally with Pillow overlays and remapped to the selected clip timeline. The interface is experimental and currently keeps the finished result only for the current app session; download it before closing or rerunning the app.

## Docker

The default image contains FFmpeg and the rendering app. To use transcription or scene detection in Docker, install the corresponding optional extras in the image; model files for Whisper are downloaded and cached at runtime.

## Project direction

1. Reliable local rendering pipeline.
2. Speech transcription and timestamped subtitles.
3. Visual shot-boundary detection.
4. Heuristic scene-aligned moment ranking.
5. Local frame captioning and hook/story-structure suggestions.
6. Richer temporal scene understanding and semantic storytelling.
7. Automatic pacing, cuts, and music ducking.
8. Creator style profiles and export presets for more platforms.

Large raw videos should be processed by a local worker or dedicated storage-backed service rather than committed to Git or pushed through GitHub Actions.

## Privacy and licensing

Transcription and scene detection run locally after dependencies and models are installed. Do not commit raw personal videos, credentials, model files, or unlicensed music. Use assets you own or have permission to use. See `.gitignore`.

## Contributing

Issues and pull requests are welcome. Add tests for new behavior and keep video assets out of the repository.
