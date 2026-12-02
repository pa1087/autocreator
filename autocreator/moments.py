"""Heuristic ranking of short-form video moments.

Scores use clip duration and overlap with timestamped speech. They do not
measure emotion, narrative meaning, or visual quality.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Mapping, Sequence


def rank_moments(
    scenes: Sequence[Mapping[str, object]],
    transcript_segments: Iterable[Mapping[str, object]],
    min_seconds: float = 15.0,
    max_seconds: float = 60.0,
    limit: int = 10,
    visual_scenes: Sequence[Mapping[str, object]] | None = None,
) -> list[dict[str, object]]:
    """Rank scene-aligned windows using duration, speech, and optional frame captions."""
    if min_seconds <= 0 or max_seconds < min_seconds:
        raise ValueError("Require 0 < min_seconds <= max_seconds.")
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    ordered = sorted(scenes, key=lambda item: float(item["start_seconds"]))
    speech = []
    for segment in transcript_segments:
        start = max(0.0, float(segment.get("start", 0.0)))
        end = float(segment.get("end", start))
        text = str(segment.get("text", "")).strip()
        if end > start and text:
            speech.append({"start": start, "end": end, "text": text})

    visual_by_scene = {
        int(item.get("scene", index + 1)): str(item.get("description", "")).strip()
        for index, item in enumerate(visual_scenes or [])
    }
    candidates: list[dict[str, object]] = []
    # Short source videos still need a usable candidate. Relax the minimum only
    # when the complete detected timeline itself is shorter than the default.
    effective_min_seconds = min_seconds
    if ordered:
        timeline_duration = max(float(item["end_seconds"]) for item in ordered) - min(
            float(item["start_seconds"]) for item in ordered
        )
        if 0 < timeline_duration < min_seconds:
            effective_min_seconds = timeline_duration
    seen: set[tuple[float, float]] = set()
    for first in range(len(ordered)):
        start = float(ordered[first]["start_seconds"])
        for last in range(first, len(ordered)):
            end = float(ordered[last]["end_seconds"])
            duration = end - start
            if duration > max_seconds:
                break
            if duration < effective_min_seconds:
                continue
            key = (round(start, 3), round(end, 3))
            if key in seen:
                continue
            seen.add(key)

            overlapping = []
            spoken_seconds = 0.0
            word_count = 0
            for segment in speech:
                overlap = max(0.0, min(end, segment["end"]) - max(start, segment["start"]))
                if overlap:
                    overlapping.append(segment)
                    spoken_seconds += overlap
                    word_count += len(segment["text"].split())
            speech_coverage = min(1.0, spoken_seconds / duration)
            words_per_minute = word_count / duration * 60.0
            duration_score = max(0.0, 1.0 - abs(duration - 30.0) / 30.0)
            density_score = min(1.0, words_per_minute / 150.0)
            scene_ids = [int(ordered[pos].get("scene", pos + 1)) for pos in range(first, last + 1)]
            visual_descriptions = [visual_by_scene[item] for item in scene_ids if visual_by_scene.get(item)]
            visual_coverage = len(visual_descriptions) / len(scene_ids) if scene_ids else 0.0
            score = round(100.0 * (
                0.40 * duration_score
                + 0.35 * speech_coverage
                + 0.15 * density_score
                + 0.10 * visual_coverage
            ), 2)
            candidates.append({
                "start_seconds": round(start, 3),
                "end_seconds": round(end, 3),
                "duration_seconds": round(duration, 3),
                "score": score,
                "speech_coverage": round(speech_coverage, 3),
                "words_per_minute": round(words_per_minute, 1),
                "transcript": " ".join(item["text"] for item in overlapping),
                "visual_coverage": round(visual_coverage, 3),
                "visual_descriptions": visual_descriptions,
                "scene_start": int(ordered[first].get("scene", first + 1)),
                "scene_end": int(ordered[last].get("scene", last + 1)),
                "scoring": "duration_fit_40%, speech_coverage_35%, speech_density_15%, visual_caption_coverage_10%",
            })

    return sorted(
        candidates,
        key=lambda item: (float(item["score"]), float(item["speech_coverage"])),
        reverse=True,
    )[:limit]


def find_moments(
    scenes_path: str | Path,
    transcript_path: str | Path,
    output_dir: str | Path,
    min_seconds: float = 15.0,
    max_seconds: float = 60.0,
    limit: int = 10,
    visual_path: str | Path | None = None,
) -> Path:
    """Read manifests, rank scene-aligned moments, and write best-moments.json."""
    scenes_payload = json.loads(Path(scenes_path).read_text(encoding="utf-8"))
    transcript_payload = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    visual_scenes = []
    if visual_path is not None:
        visual_payload = json.loads(Path(visual_path).read_text(encoding="utf-8"))
        visual_scenes = visual_payload.get("scenes", [])
    ranked = rank_moments(
        scenes_payload.get("scenes", []),
        transcript_payload.get("segments", []),
        min_seconds=min_seconds,
        max_seconds=max_seconds,
        limit=limit,
        visual_scenes=visual_scenes,
    )
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "best-moments.json"
    payload = {
        "method": "scene-aligned heuristic ranking",
        "semantic_ai_understanding": False,
        "visual_captions_included": visual_path is not None,
        "candidate_count": len(ranked),
        "min_seconds": min_seconds,
        "max_seconds": max_seconds,
        "moments": ranked,
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path
