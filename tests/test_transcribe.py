from pathlib import Path
from types import SimpleNamespace

from autocreator.transcribe import format_timestamp, write_transcription


def test_format_timestamp_rounds_milliseconds() -> None:
    assert format_timestamp(65.2376) == "00:01:05,238"


def test_write_transcription_creates_text_and_srt(tmp_path: Path) -> None:
    segments = [
        SimpleNamespace(start=0.0, end=1.25, text=" Hello there. "),
        SimpleNamespace(start=1.5, end=2.0, text="Welcome!"),
    ]

    text_path, srt_path = write_transcription(segments, tmp_path)

    assert text_path.read_text(encoding="utf-8") == "Hello there.\nWelcome!\n"
    assert srt_path.read_text(encoding="utf-8") == (
        "1\n00:00:00,000 --> 00:00:01,250\nHello there.\n\n"
        "2\n00:00:01,500 --> 00:00:02,000\nWelcome!\n"
    )


import importlib.util

_script_path = Path(__file__).resolve().parents[1] / "scripts" / "hack_to_post.py"
_spec = importlib.util.spec_from_file_location("hack_to_post", _script_path)
_hack_to_post = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(_hack_to_post)
transcript_quality_error = _hack_to_post.transcript_quality_error


def test_repetitive_transcript_is_rejected_with_clear_reason() -> None:
    stats = {
        "characters": 300, "segments": 8, "words": 50,
        "telugu_script_ratio": 0.95, "unique_word_ratio": 0.21,
    }
    reason = transcript_quality_error(stats, "te")
    assert reason is not None
    assert "21%" in reason


def test_good_transcript_passes_quality_gate() -> None:
    stats = {
        "characters": 500, "segments": 12, "words": 90,
        "telugu_script_ratio": 0.92, "unique_word_ratio": 0.58,
    }
    assert transcript_quality_error(stats, "te") is None


def test_thin_transcript_is_rejected() -> None:
    stats = {
        "characters": 20, "segments": 1, "words": 4,
        "telugu_script_ratio": 0.90, "unique_word_ratio": 0.75,
    }
    assert "too thin" in transcript_quality_error(stats, "te")
