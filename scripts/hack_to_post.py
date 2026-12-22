#!/usr/bin/env python3
"""Build a source-grounded English Instagram tutorial draft from an authorized Reel.

Downloads accessible video, samples frames, transcribes Telugu speech, analyzes visible
screens with a local vision model, and drafts a human-reviewable carousel. Never publishes.
"""
from __future__ import annotations
import argparse, base64, json, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)

def ollama_generate(model: str, prompt: str, endpoint: str, images: list[str] | None = None,
                    timeout: int = 900) -> str:
    body = {"model": model, "prompt": prompt, "stream": False,
            "options": {"temperature": 0.1}}
    if images:
        body["images"] = images
    req = urllib.request.Request(endpoint.rstrip("/") + "/api/generate",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        raise RuntimeError(
            f"Ollama request failed ({model}): HTTP {exc.code} {exc.reason}; "
            f"response: {detail or '[empty response body]'}"
        ) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Ollama request failed ({model}): {exc}") from exc
    answer = result.get("response", "").strip()
    if not answer:
        raise RuntimeError(f"Ollama returned an empty response for {model}.")
    return answer

def acquire_media(source: str, workdir: Path) -> tuple[Path, Path | None]:
    workdir.mkdir(parents=True, exist_ok=True)
    candidate = Path(source).expanduser()
    if candidate.is_file():
        video = candidate.resolve()
    else:
        if not re.match(r"^https?://", source):
            raise ValueError(f"Input is neither a local file nor an HTTP(S) URL: {source}")
        template = str(workdir / "source.%(ext)s")
        run([sys.executable, "-m", "yt_dlp", "--no-playlist", "--merge-output-format", "mp4",
             "-f", "bv*+ba/b", "-o", template, source])
        found = [p for p in workdir.glob("source.*") if p.suffix.lower() in
                 {".mp4", ".mkv", ".webm", ".mov", ".m4v"}]
        if not found:
            raise FileNotFoundError("No video downloaded. The Reel may require login or block access.")
        video = found[0]
    audio = workdir / "tutorial-audio.wav"
    run(["ffmpeg", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", str(audio)])
    frames_dir = workdir / "frames"
    frames_dir.mkdir(exist_ok=True)
    # One frame every 7 seconds, capped at 12; timestamps are burned into filenames.
    duration_text = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(video)], text=True).strip()
    duration = float(duration_text)
    count = min(12, max(2, int(duration // 7)))
    timestamps = sorted({max(1, min(int(duration) - 1, int((i + 0.5) * duration / count))) for i in range(count)})
    frames = []
    for i, second in enumerate(timestamps):
        target = frames_dir / f"frame_{i:02d}_{second:03d}s.jpg"
        run(["ffmpeg", "-y", "-ss", str(second), "-i", str(video), "-frames:v", "1",
             "-vf", "scale='min(640,iw)':-2", "-q:v", "7", str(target)])
        if target.exists() and target.stat().st_size:
            frames.append(target)
    return audio, frames

def transcribe(audio: Path, model_name: str, language: str | None) -> tuple[str, dict]:
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="auto", compute_type="int8")
    segments, info = model.transcribe(str(audio), language=language, vad_filter=True,
        beam_size=5, condition_on_previous_text=False, word_timestamps=True)
    rows = list(segments)
    lines = [f"[{s.start:07.2f}-{s.end:07.2f}] {s.text.strip()}"
             for s in rows if s.text.strip()]
    transcript = "\n".join(lines)
    words = re.findall(r"[^\W_]+", transcript, flags=re.UNICODE)
    if len(transcript) < 100 or len(rows) < 3 or len(words) < 15:
        raise RuntimeError(f"Transcript too thin ({len(rows)} segments, {len(words)} words); refusing to draft.")
    if language == "te" and len(re.findall(r"[\u0600-\u06ff]", transcript)) > 3:
        raise RuntimeError("Unexpected Arabic-script output in Telugu mode; refusing to draft.")
    if len(set(w.lower() for w in words)) < max(8, len(words) * 0.25):
        raise RuntimeError("Transcript appears excessively repetitive; refusing to draft.")
    stats = {"language": info.language, "language_probability": round(info.language_probability, 3),
             "segments": len(rows), "words": len(words), "characters": len(transcript),
             "duration_seconds": round(rows[-1].end, 1)}
    print("Transcription quality:", json.dumps(stats))
    return transcript, stats

def analyze_frames(frames: list[Path], model: str, endpoint: str) -> str:
    if not frames:
        return "No video frames available. Do not infer any on-screen actions."

    # Keep each Ollama request small: Qwen-VL can reject a large multi-image
    # payload with HTTP 400 on modest hosted runners.
    notes: list[str] = []
    failures: list[str] = []
    batch_size = 2
    for offset in range(0, len(frames), batch_size):
        batch = frames[offset:offset + batch_size]
        images = [base64.b64encode(p.read_bytes()).decode("ascii") for p in batch]
        frame_labels = ", ".join(p.name for p in batch)
        prompt = f"""Analyze these sequential screenshots from one mobile-app tutorial.
Frames in this request, in order: {frame_labels}

For each frame, report only clearly visible facts: app/screen identity if legible,
selected controls, visible button/menu text exactly, and any action visually evident.
Do not infer taps between frames, hidden screens, or text too small to read.
Mark uncertain items [UNREADABLE]. If two frames conflict, describe the change
without guessing why. Keep observations concise and identify each frame by filename.
These notes will be cross-checked against the spoken transcript; never invent steps."""
        try:
            notes.append(ollama_generate(model, prompt, endpoint, images=images, timeout=900))
        except RuntimeError as exc:
            message = str(exc).replace("\n", " ")[:1200]
            failures.append(f"{frame_labels}: {message}")
            print(f"WARNING: vision batch failed; continuing: {message}", file=sys.stderr)

    if notes:
        if failures:
            notes.append("VISION LIMITATIONS (some frame batches failed):\n" + "\n".join(failures))
        return "\n\n".join(notes)
    return (
        "Visual analysis unavailable: every Ollama vision batch failed. "
        "Do not infer any on-screen actions.\n" + "\n".join(failures)
    )


def draft_post(transcript: str, visual_notes: str, model: str, endpoint: str, creator: str) -> str:
    prompt = f"""You are a meticulous technical editor. Create a useful English Instagram carousel
from the source material below. Creator attribution: {creator}.

NON-NEGOTIABLE EVIDENCE RULES:
- Spoken transcript and visible frame notes are the only evidence.
- Translate Telugu explanations into clear, simple English. Preserve spoken English UI labels.
- Use visual notes only for text/actions clearly visible. Frames are sparse; never infer unseen taps.
- If speech and frames disagree, flag the conflict [VERIFY] and do not choose a side.
- Never add generic iPhone knowledge, assumed settings, apps, button names, menu paths, or steps.
- If evidence is insufficient for a complete tutorial, say so clearly and create a short "what we could verify" draft rather than filling gaps.
- Every step must be traceable to a spoken timestamp or a clearly visible frame observation.
- Put [VERIFY] beside every ambiguous item; do not hide uncertainty.
- Do not claim the hack was tested. Paraphrase; don't copy the creator's distinctive wording.
- Include "Inspired by a tutorial from {creator}".
- Create exactly 5 genuinely different carousel slides:
  Slide 1: specific hook and outcome.
  Slide 2: what the feature does / prerequisites, only if supported.
  Slides 3-4: distinct, ordered steps, only if supported.
  Slide 5: recap and caveats.
- Follow with a concise caption and exactly 5 relevant hashtags.
- Finish with a SOURCE CHECK: list the key steps and cite transcript timestamps or frame numbers; label unsupported details NOT VERIFIED.
- Avoid repeating the same text across slides.

TRANSCRIPT:
{transcript}

VISUAL FRAME OBSERVATIONS:
{visual_notes}
"""
    return ollama_generate(model, prompt, endpoint)

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", help="Local video path or accessible media URL")
    p.add_argument("--creator", default="the original creator")
    p.add_argument("--model", default="large-v3-turbo")
    p.add_argument("--language", default="te")
    p.add_argument("--vision-model", default="qwen2.5vl:3b")
    p.add_argument("--ollama-model", default="qwen2.5:3b")
    p.add_argument("--ollama-url", default="http://localhost:11434")
    p.add_argument("--output", default="output/hack-post")
    args = p.parse_args()
    out = Path(args.output).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    audio, frames = acquire_media(args.source, out / "work")
    transcript, stats = transcribe(audio, args.model, None if args.language == "auto" else args.language)
    (out / "transcript.txt").write_text(transcript + "\n", encoding="utf-8")
    visual = analyze_frames(frames, args.vision_model, args.ollama_url)
    (out / "visual-notes.txt").write_text(visual + "\n", encoding="utf-8")
    post = draft_post(transcript, visual, args.ollama_model, args.ollama_url, args.creator)
    (out / "instagram-post.md").write_text(post + "\n", encoding="utf-8")
    (out / "quality-report.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(f"Frames analyzed: {len(frames)}")
    print(f"Transcript: {out / 'transcript.txt'}")
    print(f"Visual notes: {out / 'visual-notes.txt'}")
    print(f"Draft: {out / 'instagram-post.md'}")
    print("HUMAN REVIEW REQUIRED. This pipeline does not publish.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, FileNotFoundError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
