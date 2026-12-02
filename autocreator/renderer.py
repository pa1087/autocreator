"""FFmpeg-based vertical video renderer."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class RenderError(RuntimeError):
    """Raised when FFmpeg rendering fails."""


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
    if subtitles:
        subtitle_path = Path(subtitles)
        if not subtitle_path.is_file():
            raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")
        escaped = str(subtitle_path.resolve()).replace("\\", "/").replace(":", "\\:")
        filters.append(f" subtitles='{escaped}'".strip())

    command = [ffmpeg, "-y", "-i", str(source_path)]
    if music:
        music_path = Path(music)
        if not music_path.is_file():
            raise FileNotFoundError(f"Music file not found: {music_path}")
        command.extend(["-i", str(music_path)])

    command.extend(["-vf", ",".join(filters), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "20", "-pix_fmt", "yuv420p"])
    if music:
        # Simple first-pass bed: replace source audio with the provided music track.
        command.extend(["-map", "0:v:0", "-map", "1:a:0", "-shortest",
                        "-c:a", "aac", "-b:a", "192k"])
    else:
        command.extend(["-map", "0:v:0", "-map", "0:a?", "-c:a", "aac"])
    command.extend(["-movflags", "+faststart", str(output_path)])

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "")[-3000:]
        raise RenderError(f"FFmpeg failed: {detail}") from exc
    return output_path
