"""Heuristic activity intervals from sampled visual-change signals."""
from __future__ import annotations

from typing import Mapping, Sequence


def detect_visual_activity(
    scenes: Sequence[Mapping[str, object]],
    change_threshold: float = 0.08,
    limit: int = 50,
) -> list[dict[str, object]]:
    """Return high-change sample intervals; this is not semantic action recognition."""
    if not 0.0 <= change_threshold <= 1.0:
        raise ValueError("change_threshold must be between 0 and 1.")
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    events: list[dict[str, object]] = []
    for scene in scenes:
        frames = scene.get("frames", [])
        if not isinstance(frames, Sequence) or isinstance(frames, (str, bytes)):
            continue
        previous_time = float(scene.get("start_seconds", 0.0))
        for frame in frames:
            if not isinstance(frame, Mapping):
                continue
            timestamp = float(frame.get("timestamp_seconds", previous_time))
            raw_change = frame.get("change_from_previous")
            if raw_change is not None:
                change = float(raw_change)
                if change >= change_threshold:
                    events.append({
                        "type": "high_visual_change",
                        "start_seconds": round(previous_time, 3),
                        "end_seconds": round(timestamp, 3),
                        "peak_change_score": round(change, 4),
                        "scene": scene.get("scene"),
                        "frame_description": str(frame.get("description", "")).strip(),
                        "interpretation": "A large pixel-level difference between sampled frames; the cause is unknown.",
                    })
            previous_time = timestamp

    return sorted(
        events,
        key=lambda event: float(event["peak_change_score"]),
        reverse=True,
    )[:limit]
