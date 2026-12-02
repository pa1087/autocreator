"""Shot-boundary detection using PySceneDetect.

This is visual segmentation, not semantic AI understanding: it finds visual cuts
and exports candidate shots for later ranking and storytelling features.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable


def build_scene_records(scene_ranges: Iterable[tuple[float, float]]) -> list[dict[str, float | int]]:
    """Convert (start_seconds, end_seconds) pairs into stable scene records."""
    records: list[dict[str, float | int]] = []
    for index, (start, end) in enumerate(scene_ranges, start=1):
        start_seconds = round(float(start), 3)
        end_seconds = round(float(end), 3)
        if end_seconds <= start_seconds:
            continue
        records.append({
            "scene": index,
            "start_seconds": start_seconds,
            "end_seconds": end_seconds,
            "duration_seconds": round(end_seconds - start_seconds, 3),
        })
    return records


def detect_scenes(
    source: str | Path,
    output_dir: str | Path,
    threshold: float = 27.0,
    min_scene_seconds: float = 1.0,
) -> Path:
    """Detect visual shot boundaries and write output/scenes.json."""
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Video not found: {source_path}")
    if threshold <= 0:
        raise ValueError("Scene threshold must be greater than zero.")
    if min_scene_seconds < 0:
        raise ValueError("Minimum scene duration cannot be negative.")

    try:
        from scenedetect import SceneManager, open_video
        from scenedetect.detectors import ContentDetector
    except ImportError as exc:
        raise RuntimeError(
            'Scene detection requires the vision extra. Install it with: pip install -e ".[vision]"'
        ) from exc

    try:
        video = open_video(str(source_path))
        manager = SceneManager()
        manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=round(min_scene_seconds * video.frame_rate)))
        manager.detect_scenes(video, show_progress=False)
        ranges = [
            (start.get_seconds(), end.get_seconds())
            for start, end in manager.get_scene_list()
        ]
        records = build_scene_records(ranges)
    except Exception as exc:
        raise RuntimeError(f"Scene detection failed: {exc}") from exc

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "scenes.json"
    payload = {
        "source": str(source_path),
        "method": "PySceneDetect ContentDetector",
        "semantic_ai_analysis": False,
        "threshold": threshold,
        "min_scene_seconds": min_scene_seconds,
        "scene_count": len(records),
        "scenes": records,
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path
