#!/usr/bin/env python3
"""Turn an authorized tutorial video into a complete English Instagram post.

Source media stays local. This script never publishes or uploads content.
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)

def obtain_video(source: str, workdir: Path) -> Path:
    candidate = Path(source).expanduser()
    if candidate.is_file():
        return candidate.resolve()
    if not re.match(r"^https?://", source):
        raise ValueError(f"Input is neither a local file nor an HTTP(S) URL: {source}")
    workdir.mkdir(parents=True, exist_ok=True)
    output = workdir / "source.%(ext)s"
    # Use only media you own or have permission to download and process.
    run([sys.executable, "-m", "yt_dlp", "--no-playlist", "-f", "bv*+ba/b",
         "--merge-output-format", "mp4", "-o", str(output), source])
    videos = [p for p in sorted(workdir.glob("source.*"))
              if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"}]
    if not videos:
        raise FileNotFoundError("No downloaded video found. The platform may require login or block access.")
    return videos[0]

def transcribe(video: Path, model_name: str, language: str | None) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Install transcription dependency: pip install faster-whisper") from exc
    model = WhisperModel(model_name, device="auto", compute_type="int8")
    segments, _ = model.transcribe(str(video), language=language, vad_filter=True,
                                   beam_size=5, word_timestamps=True)
    lines = [f"[{s.start:07.2f}-{s.end:07.2f}] {s.text.strip()}"
             for s in segments if s.text.strip()]
    if not lines:
        raise RuntimeError("No speech detected. Check the source audio or try another Whisper model.")
    return "\n".join(lines)

def ask_ollama(transcript: str, model: str, endpoint: str, creator: str) -> str:
    prompt = f"""You are an exacting technology tutorial editor. Convert this transcript into a
complete, original-English Instagram carousel/post. Source creator: {creator}.

ACCURACY RULES:
- Include EVERY distinct hack, instruction, step, setting, menu path, caveat, warning,
  requirement, example, and useful tip the speaker mentions, in the same order.
- Do not silently omit minor details or merge steps if that loses information.
- Do not invent UI labels, settings, compatibility, or claims.
- If a word/setting is unclear, mark it [VERIFY: ...] instead of guessing.
- Correct speech-to-text errors only when the intended term is clear from context.
- Explain in plain, professional English for a broad audience.
- Paraphrase; do not imitate the creator's wording or reproduce their video/audio.
- Separate source claims from any extra fact-check notes.
- Include visible attribution: "Inspired by a tutorial from {creator}".
- Output Markdown with: title/hook; prerequisites; one numbered section for every
  source point; exact steps; caveats; quick recap; caption; and 5 relevant hashtags.
- Add a "Coverage checklist" listing all source points and confirming each is included.
- If details are insufficient to give a safe exact step, say so.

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
    p.add_argument("source", help="Local video path or accessible video URL")
    p.add_argument("--creator", default="the original creator")
    p.add_argument("--model", default="base", help="Whisper model size")
    p.add_argument("--language", default="en", help="Speech language code; use auto to detect")
    p.add_argument("--ollama-model", default="llama3.2:3b")
    p.add_argument("--ollama-url", default="http://localhost:11434")
    p.add_argument("--output", default="output/hack-post")
    args = p.parse_args()
    out = Path(args.output).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    video = obtain_video(args.source, out / "work")
    transcript = transcribe(video, args.model, None if args.language == "auto" else args.language)
    (out / "transcript.txt").write_text(transcript + "\n", encoding="utf-8")
    post = ask_ollama(transcript, args.ollama_model, args.ollama_url, args.creator)
    (out / "instagram-post.md").write_text(post + "\n", encoding="utf-8")
    print(f"Source video: {video}\nTranscript: {out / 'transcript.txt'}\nDraft post: {out / 'instagram-post.md'}")
    print("Review [VERIFY] items and check every instruction on the actual device before publishing.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, FileNotFoundError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
