"""Video metadata inspection using FFprobe."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


class ProbeError(RuntimeError):
    """Raised when FFprobe cannot inspect a video."""


def probe_video(path: str | Path) -> dict[str, Any]:
    video_path = Path(path)
    if not video_path.is_file():
        raise FileNotFoundError(f"Video not found: {video_path}")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ProbeError("ffprobe was not found. Install FFmpeg and add it to PATH.")

    command = [
        ffprobe, "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(video_path),
    ]
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        metadata = json.loads(result.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        raise ProbeError(f"Could not inspect video: {exc}") from exc

    streams = metadata.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video_stream is None:
        raise ProbeError("The input file does not contain a video stream.")

    return {
        "path": str(video_path),
        "duration": float(metadata.get("format", {}).get("duration", 0) or 0),
        "width": int(video_stream.get("width", 0)),
        "height": int(video_stream.get("height", 0)),
        "video_codec": video_stream.get("codec_name"),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }
