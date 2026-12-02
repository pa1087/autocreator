"""Build a reviewable, deterministic edit decision list from ranked moments."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Sequence


def build_edit_decision_list(
    moments: Sequence[Mapping[str, object]],
    action_scenes: Sequence[Mapping[str, object]] | None = None,
    limit: int = 3,
    target_duration: float = 90.0,
) -> dict[str, object]:
    """Select high-scoring non-overlapping source ranges; never edits the source video."""
    if limit < 1 or target_duration <= 0:
        raise ValueError("limit and target_duration must be positive")

    candidates = sorted(
        moments,
        key=lambda item: (-float(item.get("score", 0.0)), float(item["start_seconds"])),
    )
    chosen: list[dict[str, object]] = []
    total = 0.0
    for candidate in candidates:
        start = float(candidate["start_seconds"])
        end = float(candidate["end_seconds"])
        if start < 0 or end <= start:
            continue
        duration = end - start
        if any(start < float(item["source_end_seconds"]) and end > float(item["source_start_seconds"]) for item in chosen):
            continue
        if chosen and total + duration > target_duration:
            continue
        actions = []
        for scene in action_scenes or []:
            scene_start = float(scene.get("start_seconds", 0.0))
            scene_end = float(scene.get("end_seconds", scene_start))
            if scene_start < end and scene_end > start:
                for action in scene.get("actions", []):
                    actions.append({
                        "label": str(action.get("label", "")),
                        "average_score": float(action.get("average_score", 0.0)),
                    })
        actions.sort(key=lambda item: (-item["average_score"], item["label"]))
        chosen.append({
            "clip_id": f"clip_{len(chosen) + 1:02d}",
            "source_start_seconds": round(start, 3),
            "source_end_seconds": round(end, 3),
            "duration_seconds": round(duration, 3),
            "moment_score": float(candidate.get("score", 0.0)),
            "transcript_excerpt": str(candidate.get("transcript", "")),
            "visual_descriptions": list(candidate.get("visual_descriptions", [])),
            "recognized_actions": actions[:5],
            "selection_reason": "Highest-ranked non-overlapping scene-aligned candidate within the requested duration budget.",
        })
        total += duration
        if len(chosen) >= limit:
            break

    chosen.sort(key=lambda item: float(item["source_start_seconds"]))
    for index, item in enumerate(chosen, start=1):
        item["sequence"] = index
    return {
        "format_version": 1,
        "method": "greedy selection from heuristic moment scores",
        "requires_human_review": True,
        "source_ranges_are_unmodified": True,
        "target_duration_seconds": target_duration,
        "planned_duration_seconds": round(total, 3),
        "clip_count": len(chosen),
        "clips": chosen,
        "limitations": "This is a reviewable edit decision list, not a rendered edit. Moment scores are heuristic; action labels are optional model estimates and are not proof of an event. Review every source range before publishing.",
    }


def create_edit_decision_list(
    moments_path: str | Path,
    output_dir: str | Path,
    actions_path: str | Path | None = None,
    limit: int = 3,
    target_duration: float = 90.0,
) -> Path:
    """Load analysis manifests and write edit-decision-list.json."""
    moments_payload = json.loads(Path(moments_path).read_text(encoding="utf-8"))
    action_scenes = []
    if actions_path is not None:
        action_payload = json.loads(Path(actions_path).read_text(encoding="utf-8"))
        action_scenes = action_payload.get("scenes", [])
    payload = build_edit_decision_list(
        moments_payload.get("moments", []), action_scenes,
        limit=limit, target_duration=target_duration,
    )
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "edit-decision-list.json"
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path
