"""FFmpeg-based vertical video renderer, including EDL-driven clip assembly."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Mapping


class RenderError(RuntimeError):
    """Raised when FFmpeg rendering fails."""


def _run(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "")[-3000:]
        raise RenderError(f"FFmpeg failed: {detail}") from exc


def supports_subtitle_burn_in() -> bool:
    """Return whether the installed FFmpeg build exposes the subtitles filter."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-filters"],
            check=False, capture_output=True, text=True,
        )
    except OSError:
        return False
    return result.returncode == 0 and any(
        len(line.split()) > 1 and line.split()[1] == "subtitles"
        for line in result.stdout.splitlines()
        if line.strip() and not line.lstrip().startswith("--")
    )


def render_vertical(
    source: str | Path,
    destination: str | Path,
    subtitles: str | Path | None = None,
    music: str | Path | None = None,
) -> Path:
    source_path = Path(source)
    output_path = Path(destination)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source video not found: {source_path}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg was not found. Install FFmpeg and add it to PATH.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    filters = ["scale=1080:1920:force_original_aspect_ratio=increase", "crop=1080:1920"]
    subtitles_available = supports_subtitle_burn_in()
    if subtitles:
        subtitle_path = Path(subtitles)
        if not subtitle_path.is_file():
            raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")
        if subtitles_available:
            escaped = str(subtitle_path.resolve()).replace("\\", "\\\\")
            for character in (":", "'", ",", "[", "]", " "):
                escaped = escaped.replace(character, "\\" + character)
            filters.append(f"subtitles=filename={escaped}")
        else:
            print(
                "WARNING: This FFmpeg build has no subtitles filter; "
                f"the video will render without burned-in captions. SRT saved at: {subtitle_path}"
            )

    command = [ffmpeg, "-y", "-i", str(source_path)]
    if music:
        music_path = Path(music)
        if not music_path.is_file():
            raise FileNotFoundError(f"Music file not found: {music_path}")
        command.extend(["-i", str(music_path)])

    command.extend(["-vf", ",".join(filters), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "20", "-pix_fmt", "yuv420p"])
    if music:
        command.extend(["-map", "0:v:0", "-map", "1:a:0", "-shortest",
                        "-c:a", "aac", "-b:a", "192k"])
    else:
        command.extend(["-map", "0:v:0", "-map", "0:a?", "-c:a", "aac"])
    command.extend(["-movflags", "+faststart", str(output_path)])
    _run(command)
    return output_path


def render_edit_decision_list(
    source: str | Path,
    decision_list: str | Path | Mapping[str, object],
    destination: str | Path,
    subtitles: str | Path | None = None,
    music: str | Path | None = None,
) -> Path:
    """Cut selected source ranges, concatenate them in EDL order, and render 9:16."""
    source_path = Path(source)
    output_path = Path(destination)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source video not found: {source_path}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg was not found. Install FFmpeg and add it to PATH.")

    payload = decision_list if isinstance(decision_list, Mapping) else json.loads(
        Path(decision_list).read_text(encoding="utf-8")
    )
    clips = payload.get("clips", [])
    if not clips:
        raise RenderError("The edit decision list contains no clips to render.")

    ranges: list[tuple[float, float]] = []
    for clip in clips:
        start = float(clip["source_start_seconds"])
        end = float(clip["source_end_seconds"])
        if start < 0 or end <= start:
            raise RenderError(f"Invalid source range: {start}–{end}")
        ranges.append((start, end))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="autocreator-edit-") as temp_dir:
        temp_path = Path(temp_dir)
        segment_paths = []
        for index, (start, end) in enumerate(ranges, start=1):
            segment_path = temp_path / f"segment-{index:03d}.mp4"
            _run([
                ffmpeg, "-y", "-ss", f"{start:.3f}", "-i", str(source_path),
                "-t", f"{end - start:.3f}",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-map", "0:v:0", "-map", "0:a?",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-avoid_negative_ts", "make_zero", str(segment_path),
            ])
            segment_paths.append(segment_path)

        concat_file = temp_path / "concat.txt"
        concat_file.write_text(
            "".join(f"file '{path.as_posix()}'\n" for path in segment_paths),
            encoding="utf-8",
        )
        joined_path = temp_path / "joined.mp4"
        _run([
            ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c", "copy", str(joined_path),
        ])
        return render_vertical(joined_path, output_path, subtitles=subtitles, music=music)
