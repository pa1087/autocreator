"""Optional local CLIP-based semantic tags for sampled video frames.

This is frame-level image-text matching, not temporal action recognition.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

DEFAULT_EVENT_LABELS = [
    "a person singing", "a person dancing", "a person speaking to camera",
    "a person playing a musical instrument", "a person cooking food",
    "a person eating", "a person walking", "a person running",
    "a person exercising", "a person traveling in a car",
    "a person riding a bicycle", "a person swimming", "a person hiking",
    "a person working on a computer", "a group of people socializing",
    "a scenic landscape", "a city street", "an animal in the scene",
]


def rank_frame_labels(scores: Sequence[dict[str, object]], limit: int = 5) -> list[dict[str, object]]:
    """Return the highest-scoring candidate labels in stable descending order."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    normalized = [
        {"label": str(item["label"]), "score": float(item["score"])}
        for item in scores
    ]
    return sorted(normalized, key=lambda item: (-item["score"], item["label"]))[:limit]


def recognize_scene_events(
    source: str | Path,
    scenes_path: str | Path,
    output_dir: str | Path,
    model_id: str = "openai/clip-vit-base-patch32",
    samples_per_scene: int = 3,
    candidate_labels: Sequence[str] = DEFAULT_EVENT_LABELS,
    top_k: int = 5,
) -> Path:
    """Score sampled scene frames against candidate labels using local CLIP inference."""
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Video not found: {source_path}")
    if samples_per_scene < 1 or top_k < 1:
        raise ValueError("samples_per_scene and top_k must be at least 1")
    labels = [str(label).strip() for label in candidate_labels if str(label).strip()]
    if len(labels) < 2:
        raise ValueError("At least two non-empty event labels are required")
    scene_payload = json.loads(Path(scenes_path).read_text(encoding="utf-8"))
    try:
        import cv2
        from PIL import Image
        from transformers import pipeline
    except ImportError as exc:
        raise RuntimeError(
            'Semantic event tagging requires the captioning extra. Install it with: pip install -e ".[vision,captioning]"'
        ) from exc

    from .visual import scene_sample_times

    try:
        classifier = pipeline("zero-shot-image-classification", model=model_id, device=-1)
        capture = cv2.VideoCapture(str(source_path))
        if not capture.isOpened():
            raise RuntimeError(f"Could not open video: {source_path}")
        scene_results = []
        try:
            for index, scene in enumerate(scene_payload.get("scenes", []), start=1):
                start, end = float(scene["start_seconds"]), float(scene["end_seconds"])
                frame_results = []
                for timestamp in scene_sample_times(start, end, samples_per_scene):
                    capture.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000.0)
                    ok, frame = capture.read()
                    if not ok:
                        continue
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    predictions = classifier(Image.fromarray(rgb), candidate_labels=labels)
                    frame_results.append({
                        "timestamp_seconds": timestamp,
                        "top_events": rank_frame_labels(predictions, top_k),
                    })
                counts: dict[str, int] = {}
                score_totals: dict[str, float] = {}
                for frame in frame_results:
                    for prediction in frame["top_events"]:
                        label = str(prediction["label"])
                        counts[label] = counts.get(label, 0) + 1
                        score_totals[label] = score_totals.get(label, 0.0) + float(prediction["score"])
                aggregated = [
                    {"label": label, "frames_present": count,
                     "average_score": round(score_totals[label] / count, 4)}
                    for label, count in counts.items()
                ]
                aggregated.sort(key=lambda item: (-item["frames_present"], -item["average_score"], item["label"]))
                scene_results.append({
                    "scene": int(scene.get("scene", index)),
                    "start_seconds": start,
                    "end_seconds": end,
                    "frame_count": len(frame_results),
                    "events": aggregated[:top_k],
                    "frames": frame_results,
                })
        finally:
            capture.release()
    except Exception as exc:
        raise RuntimeError(f"Semantic event tagging failed: {exc}") from exc

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "semantic-events.json"
    output_path.write_text(json.dumps({
        "method": "local CLIP zero-shot image classification of sampled frames",
        "model": model_id,
        "candidate_labels": labels,
        "samples_per_scene": samples_per_scene,
        "semantic_frame_tagging": True,
        "temporal_action_recognition": False,
        "limitations": "Predictions describe sampled still frames, not motion over time. Similar-looking labels may be confused; scores are relative to the supplied candidate labels and are not calibrated probabilities. Review before using for edits.",
        "scene_count": len(scene_results),
        "scenes": scene_results,
    }, indent=2) + "\n", encoding="utf-8")
    return output_path
