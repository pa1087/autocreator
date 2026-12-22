#!/usr/bin/env python3
"""Build a source-grounded English Instagram tutorial draft from an authorized Reel.

Downloads accessible video, samples frames, transcribes Telugu speech, validates transcript
coherence, OCRs visible UI text, analyzes frames independently, and drafts for human review.
Never publishes.
"""
from __future__ import annotations
import argparse, base64, json, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

def run(cmd: list[str], capture: bool = False) -> str:
    result = subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else ""

def ollama_generate(model: str, prompt: str, endpoint: str, images: list[str] | None = None,
                    timeout: int = 900) -> str:
    body = {"model": model, "prompt": prompt, "stream": False,
            "options": {"temperature": 0.0}}
    if images:
        body["images"] = images
    req = urllib.request.Request(endpoint.rstrip("/") + "/api/generate",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        raise RuntimeError(f"Ollama request failed ({model}): HTTP {exc.code} {exc.reason}; {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Ollama request failed ({model}): {exc}") from exc
    answer = result.get("response", "").strip()
    if not answer:
        raise RuntimeError(f"Ollama returned an empty response for {model}.")
    return answer

def acquire_media(source: str, workdir: Path) -> tuple[Path, list[Path]]:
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
    duration = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video)], capture=True))
    count = min(12, max(3, int(duration // 8)))
    timestamps = sorted({max(1, min(int(duration) - 1, int((i + 0.5) * duration / count)))
                         for i in range(count)})
    frames = []
    for i, second in enumerate(timestamps):
        target = frames_dir / f"frame_{i:02d}_{second:03d}s.jpg"
        run(["ffmpeg", "-y", "-ss", str(second), "-i", str(video), "-frames:v", "1",
             "-vf", "scale='min(960,iw)':-2", "-q:v", "4", str(target)])
        if target.exists() and target.stat().st_size:
            frames.append(target)
    return audio, frames

def transcribe(audio: Path, model_name: str, language: str | None) -> tuple[str, dict]:
    """Transcribe short, independent audio windows to limit long-form Telugu drift."""
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="auto", compute_type="int8")
    chunks_dir = audio.parent / "asr_chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    # Fixed 18-second windows avoid a single decode drifting/repeating over a long Reel.
    chunk_seconds = 18
    duration = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio)], capture=True))
    transcripts = []
    all_rows = []
    for index, offset in enumerate(range(0, max(1, int(duration) + 1), chunk_seconds)):
        chunk = chunks_dir / f"chunk_{index:03d}.wav"
        run(["ffmpeg", "-y", "-ss", str(offset), "-i", str(audio), "-t", str(chunk_seconds),
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(chunk)])
        if not chunk.exists() or chunk.stat().st_size < 2048:
            continue
        segments, info = model.transcribe(str(chunk), language=language, vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 250},
            beam_size=5, best_of=5, patience=1.2, condition_on_previous_text=False,
            compression_ratio_threshold=2.4, log_prob_threshold=-1.0,
            no_speech_threshold=0.6, word_timestamps=False, chunk_length=15)
        rows = list(segments)
        for segment in rows:
            text_value = segment.text.strip()
            if text_value:
                all_rows.append((offset + segment.start, offset + segment.end, text_value))
    lines = [f"[{start:07.2f}-{end:07.2f}] {text_value}"
             for start, end, text_value in all_rows]
    transcript = "\\n".join(lines)
    words = re.findall(r"[^\\W_]+", transcript, flags=re.UNICODE)
    telugu_chars = len(re.findall(r"[\\u0c00-\\u0c7f]", transcript))
    letter_chars = len(re.findall(r"[^\\W\\d_]", transcript, flags=re.UNICODE))
    telugu_ratio = telugu_chars / max(1, letter_chars)
    unique_ratio = len(set(w.lower() for w in words)) / max(1, len(words))
    stats = {"language": language or "auto", "segments": len(all_rows), "words": len(words),
        "characters": len(transcript), "telugu_script_ratio": round(telugu_ratio, 3),
        "unique_word_ratio": round(unique_ratio, 3),
        "duration_seconds": round(all_rows[-1][1], 1) if all_rows else 0,
        "chunk_seconds": chunk_seconds, "chunks_with_speech": len({int(s // chunk_seconds) for s, _, _ in all_rows})}
    print("Transcription metrics:", json.dumps(stats))
    return transcript, stats

def transcript_quality_error(stats: dict, requested_language: str | None) -> str | None:
    """Return a fail-closed quality reason after diagnostics have been persisted."""
    if stats["characters"] < 100 or stats["segments"] < 3 or stats["words"] < 20:
        return (f"Transcript too thin ({stats['segments']} segments, "
                f"{stats['words']} words); refusing to draft.")
    if requested_language == "te" and stats["telugu_script_ratio"] < 0.55:
        return (f"Transcript failed Telugu-script validation "
                f"({stats['telugu_script_ratio']:.0%}); refusing to draft.")
    if stats["unique_word_ratio"] < 0.30:
        return (f"Transcript appears excessively repetitive "
                f"({stats['unique_word_ratio']:.0%} unique words); refusing to draft.")
    return None

def validate_transcript(transcript: str, model: str, endpoint: str) -> dict:
    prompt = f"""You are validating speech recognition, not editing it.
Assess whether this is coherent, understandable Telugu speech. Do not repair, complete,
or guess missing words. Return ONLY JSON with keys: coherent (boolean), confidence
(number 0 to 1), reason (short string), literal_english_translation (string).
If the text is mostly phonetic gibberish or cannot be translated faithfully, coherent=false
and confidence below 0.5. Transcript:
{transcript}"""
    raw = ollama_generate(model, prompt, endpoint)
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if not match:
        raise RuntimeError("Transcript validation returned no parseable JSON; refusing to draft.")
    try:
        verdict = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise RuntimeError("Transcript validation returned invalid JSON; refusing to draft.") from exc
    confidence = float(verdict.get("confidence", 0))
    translation = str(verdict.get("literal_english_translation", "")).strip()
    if verdict.get("coherent") is not True or confidence < 0.72 or len(translation) < 40:
        raise RuntimeError("Telugu transcript failed semantic validation; refusing to generate a tutorial. "
                           f"Validator: {json.dumps(verdict, ensure_ascii=False)[:1200]}")
    return verdict

def analyze_frames(frames: list[Path], model: str, endpoint: str) -> str:
    if not frames:
        raise RuntimeError("No video frames were extracted; refusing to draft.")
    notes = []
    for frame in frames:
        # OCR provides literal UI text; vision is asked only for visual state, not invented labels.
        ocr = run(["tesseract", str(frame), "stdout", "--psm", "6"], capture=True)
        encoded = base64.b64encode(frame.read_bytes()).decode("ascii")
        prompt = f"""Inspect this ONE screenshot from a mobile tutorial. Frame ID: {frame.name}.
OCR text extracted from this exact frame (may contain errors): {ocr[:2500] or '[no OCR text]'}
Describe only visible layout, app identity if unmistakable, and visible interaction state.
Do not infer a tap, previous/next screen, intent, or an action from a still image.
Do not repeat text that OCR did not detect. If uncertain, say [UNREADABLE].
Return 2-4 concise bullet points, starting with the exact frame ID. No other frame IDs."""
        try:
            answer = ollama_generate(model, prompt, endpoint, images=[encoded], timeout=900)
            if frame.name not in answer:
                answer = f"{frame.name}: [MODEL DID NOT IDENTIFY FRAME; OCR ONLY]\n{ocr}"
            notes.append(f"FRAME {frame.name}\nOCR: {ocr or '[no readable text]'}\nVISION: {answer}")
        except RuntimeError as exc:
            notes.append(f"FRAME {frame.name}\nOCR: {ocr or '[no readable text]'}\nVISION UNAVAILABLE: {exc}")
    return "\n\n".join(notes)

def draft_post(transcript: str, translation: str, visual_notes: str, model: str,
               endpoint: str, creator: str) -> str:
    prompt = f"""Create an English Instagram carousel from the evidence below.
Attribution: Inspired by a tutorial from {creator}.
Evidence rules:
- Treat the Telugu transcript and its validated literal translation as spoken evidence.
- OCR and frame observations are evidence only of text/layout visible in that specific still.
- A still image does not prove a tap or action. Never turn a visible control into an assumed instruction.
- Never add generic iPhone knowledge, settings, menus, or steps.
- If evidence does not support a complete tutorial, explicitly say so and provide only verified takeaways.
- Mark uncertain details [VERIFY]. Do not fill gaps.
- Exactly 5 slides: hook/outcome; verified feature/context; one or two supported details; caveats/what is not verified; recap.
- Include concise caption and exactly 5 relevant hashtags.
- End with SOURCE CHECK: cite transcript timestamps and exact frame IDs. List unsupported details as NOT VERIFIED.
- Do not claim the hack was tested.
VALIDATED LITERAL ENGLISH TRANSLATION:
{translation}
TELUGU TRANSCRIPT:
{transcript}
FRAME-BY-FRAME OCR AND VISUAL OBSERVATIONS:
{visual_notes}
"""
    return ollama_generate(model, prompt, endpoint)

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("--creator", default="the original creator")
    p.add_argument("--model", default="large-v3")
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
    # Persist raw ASR output and metrics before any quality gate so failed runs are diagnosable.
    (out / "transcript.txt").write_text(transcript + "\n", encoding="utf-8")
    (out / "quality-report.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    quality_error = transcript_quality_error(stats, args.language)
    if quality_error:
        raise RuntimeError(quality_error)
    try:
        verdict = validate_transcript(transcript, args.ollama_model, args.ollama_url)
    except RuntimeError as error:
        (out / "transcript-validation.json").write_text(
            json.dumps({"passed": False, "error": str(error)}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        raise
    (out / "transcript-validation.json").write_text(
        json.dumps({"passed": True, **verdict}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    visual = analyze_frames(frames, args.vision_model, args.ollama_url)
    (out / "visual-notes.txt").write_text(visual + "\n", encoding="utf-8")
    post = draft_post(transcript, verdict["literal_english_translation"], visual,
                      args.ollama_model, args.ollama_url, args.creator)
    (out / "instagram-post.md").write_text(post + "\n", encoding="utf-8")
    stats["transcript_validation_confidence"] = verdict["confidence"]
    (out / "quality-report.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(f"Frames analyzed independently: {len(frames)}")
    print(f"Transcript validation confidence: {verdict['confidence']}")
    print(f"Draft: {out / 'instagram-post.md'}")
    print("HUMAN REVIEW REQUIRED. This pipeline does not publish.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, FileNotFoundError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
