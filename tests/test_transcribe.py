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
