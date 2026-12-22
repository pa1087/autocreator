#!/usr/bin/env python3
"""Extract tutorial speech and turn it into a reviewed English Instagram draft.

The script processes audio only. It never publishes to Instagram.
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)

def extract_audio(source: str, workdir: Path) -> Path:
    workdir.mkdir(parents=True, exist_ok=True)
    audio_path = workdir / "tutorial-audio.wav"
    candidate = Path(source).expanduser()
    if candidate.is_file():
        run(["ffmpeg", "-y", "-i", str(candidate.resolve()), "-vn", "-ac", "1",
             "-ar", "16000", "-c:a", "pcm_s16le", str(audio_path)])
        return audio_path
    if not re.match(r"^https?://", source):
        raise ValueError(f"Input is neither a local file nor an HTTP(S) URL: {source}")
    template = str(workdir / "source.%(ext)s")
    run([sys.executable, "-m", "yt_dlp", "--no-playlist", "-f", "ba",
         "-x", "--audio-format", "wav", "--audio-quality", "0",
         "-o", template, source])
    matches = sorted(workdir.glob("source*.wav"))
    if not matches:
        raise FileNotFoundError("No audio file found. The platform may require login or block access.")
    run(["ffmpeg", "-y", "-i", str(matches[0]), "-vn", "-ac", "1",
         "-ar", "16000", "-c:a", "pcm_s16le", str(audio_path)])
    return audio_path

def transcribe(audio: Path, model_name: str, language: str | None) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Install transcription dependency: pip install faster-whisper") from exc
    model = WhisperModel(model_name, device="auto", compute_type="int8")
    segments, info = model.transcribe(str(audio), language=language, vad_filter=True,
                                      beam_size=5, condition_on_previous_text=False)
    rows = list(segments)
    lines = [f"[{s.start:07.2f}-{s.end:07.2f}] {s.text.strip()}"
             for s in rows if s.text.strip()]
    transcript = "\n".join(lines)
    if len(transcript) < 40 or len(rows) < 2:
        raise RuntimeError("Transcript failed the minimum-content check; refusing to generate a post.")
    # Arabic-script output is a strong sign of language mis-detection for this Telugu workflow.
    if language == "te" and len(re.findall(r"[\u0600-\u06ff]", transcript)) > 3:
        raise RuntimeError("Transcript contains unexpected Arabic-script text. Refusing to create an unreliable post.")
    print(f"Detected language: {info.language}; language probability: {info.language_probability:.2f}")
    print(f"Transcript segments: {len(rows)}; characters: {len(transcript)}")
    return transcript

def ask_ollama(transcript: str, model: str, endpoint: str, creator: str) -> str:
    prompt = f"""You are a careful technology tutorial editor. Turn the timestamped transcript below into a useful English Instagram carousel draft. Source creator: {creator}.

SOURCE-FAITHFULNESS RULES:
- Treat the transcript as the only source. Do not fill gaps using assumptions about how iOS usually works.
- Telugu speech may be mixed with English product names and UI labels. Preserve clearly spoken English labels exactly; translate the Telugu explanation into natural, simple English.
- Include each distinct spoken instruction, menu path, setting, caveat and warning in the original order.
- Never invent an app name, button, menu label, feature, compatibility claim or missing step.
- If a phrase or screen label is garbled or ambiguous, write [VERIFY: ...] and explain exactly what needs checking. Do not guess.
- Do not claim that an action works unless the speaker clearly explains it.
- Do not convert a guess into a confident instruction. If the transcript cannot support a complete step, say the step needs visual confirmation.
- Keep the English concise, practical and accessible to non-technical iPhone users.
- Paraphrase the creator; do not copy distinctive wording.
- Add attribution: "Inspired by a tutorial from {creator}".
- Structure: strong hook/title; what this helps with; requirements; numbered steps; important limitations/verification notes; short recap; caption; exactly 5 relevant hashtags.
- End with a source-coverage checklist. Mark every uncertain item as NOT VERIFIED.
- This is a draft for human review, not a claim that the steps have been independently tested.

TIMESTAMPED TRANSCRIPT:
{transcript}
"""
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False,
                          "options": {"temperature": 0.1}})
    req = urllib.request.Request(endpoint.rstrip("/") + "/api/generate",
        data=payload.encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as response:
            result = json.loads(response.read().decode())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not reach Ollama at {endpoint}: {exc}") from exc
    answer = result.get("response", "").strip()
    if not answer:
        raise RuntimeError("Ollama returned an empty response.")
    return answer

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", help="Local video/audio path or accessible media URL")
    p.add_argument("--creator", default="the original creator")
    p.add_argument("--model", default="medium", help="Whisper model size")
    p.add_argument("--language", default="te", help="Speech language code (default: te for Telugu)")
    p.add_argument("--ollama-model", default="qwen2.5:3b")
    p.add_argument("--ollama-url", default="http://localhost:11434")
    p.add_argument("--output", default="output/hack-post")
    args = p.parse_args()
    out = Path(args.output).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    audio = extract_audio(args.source, out / "work")
    transcript = transcribe(audio, args.model, None if args.language == "auto" else args.language)
    (out / "transcript.txt").write_text(transcript + "\n", encoding="utf-8")
    post = ask_ollama(transcript, args.ollama_model, args.ollama_url, args.creator)
    (out / "instagram-post.md").write_text(post + "\n", encoding="utf-8")
    print(f"Audio track: {audio}\nTranscript: {out / 'transcript.txt'}\nDraft post: {out / 'instagram-post.md'}")
    print("HUMAN REVIEW REQUIRED: verify every UI label and [VERIFY] item against the actual iPhone before publishing.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, FileNotFoundError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
