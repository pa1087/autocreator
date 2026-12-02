"""Local speech-to-text transcription using faster-whisper.

The model is downloaded on first use and runs locally; no audio is sent to a hosted API.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable


class TranscriptionError(RuntimeError):
    """Raised when local transcription cannot be completed."""


def format_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_transcription(segments: Iterable[object], output_dir: str | Path) -> tuple[Path, Path]:
    """Write Whisper segments to plain text and SubRip subtitle files."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    text_path = destination / "transcript.txt"
    srt_path = destination / "captions.srt"
    json_path = destination / "transcript.json"

    text_lines: list[str] = []
    srt_blocks: list[str] = []
    json_segments: list[dict[str, object]] = []
    for index, segment in enumerate(segments, start=1):
        text = str(getattr(segment, "text", "")).strip()
        if not text:
            continue
        text_lines.append(text)
        start_seconds = float(getattr(segment, "start", 0.0))
        end_seconds = float(getattr(segment, "end", 0.0))
        json_segments.append({"start": start_seconds, "end": end_seconds, "text": text})
        start = format_timestamp(start_seconds)
        end = format_timestamp(end_seconds)
        srt_blocks.append(f"{index}\n{start} --> {end}\n{text}")

    text_path.write_text("\n".join(text_lines) + ("\n" if text_lines else ""), encoding="utf-8")
    srt_path.write_text("\n\n".join(srt_blocks) + ("\n" if srt_blocks else ""), encoding="utf-8")
    json_path.write_text(json.dumps({"segments": json_segments}, indent=2) + "\n", encoding="utf-8")
    return text_path, srt_path


def transcribe_video(
    source: str | Path,
    output_dir: str | Path,
    model_size: str = "base",
) -> tuple[Path, Path]:
    """Transcribe a media file with a CPU-friendly local Whisper model."""
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Video not found: {source_path}")

    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptionError(
            'Local transcription requires the AI extra. Install it with: pip install -e ".[ai]"'
        ) from exc

    try:
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _info = model.transcribe(str(source_path), vad_filter=True)
        # Consume the generator before leaving this function so inference errors are caught here.
        return write_transcription(list(segments), output_dir)
    except Exception as exc:
        if isinstance(exc, TranscriptionError):
            raise
        raise TranscriptionError(f"Whisper transcription failed: {exc}") from exc
