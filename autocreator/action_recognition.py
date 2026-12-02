"""Optional local temporal action recognition with a pretrained video model.

Predictions classify short frame sequences; they are model estimates, not verified facts.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence


def clip_sample_times(start: float, end: float, frames: int = 16, clip_seconds: float = 1.0, clips: int = 1) -> list[list[float]]:
    """Build evenly distributed, ordered frame timestamps for short temporal clips."""
    if frames < 2 or clip_seconds <= 0 or clips < 1:
        raise ValueError("frames must be >= 2, clip_seconds > 0, and clips >= 1")
    if end <= start:
        return []
    duration = min(clip_seconds, end - start)
    latest_start = max(start, end - duration)
    if clips == 1:
        starts = [(start + latest_start) / 2.0]
    else:
        starts = [start + (latest_start - start) * i / (clips - 1) for i in range(clips)]
    return [
        [round(clip_start + duration * i / (frames - 1), 3) for i in range(frames)]
        for clip_start in starts
    ]


def rank_action_scores(scores: Sequence[dict[str, object]], limit: int = 5) -> list[dict[str, object]]:
    """Return highest model scores in stable descending order."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    normalized = [{"label": str(item["label"]), "score": float(item["score"])} for item in scores]
    return sorted(normalized, key=lambda item: (-item["score"], item["label"]))[:limit]


def recognize_video_actions(
    source: str | Path,
    scenes_path: str | Path,
    output_dir: str | Path,
    clips_per_scene: int = 1,
    clip_seconds: float = 1.0,
    top_k: int = 5,
) -> Path:
    """Classify short frame sequences with TorchVision's pretrained R3D-18 Kinetics-400 model."""
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Video not found: {source_path}")
    if clips_per_scene < 1 or clip_seconds <= 0 or top_k < 1:
        raise ValueError("clips_per_scene, clip_seconds, and top_k must be positive")
    scene_payload = json.loads(Path(scenes_path).read_text(encoding="utf-8"))
    try:
        import cv2
        import numpy as np
        import torch
        from torchvision.models.video import R3D_18_Weights, r3d_18
    except ImportError as exc:
        raise RuntimeError(
            'Temporal action recognition requires the action extra. Install it with: pip install -e ".[vision,action]"'
        ) from exc

    try:
        weights = R3D_18_Weights.DEFAULT
        model = r3d_18(weights=weights).eval()
        preprocess = weights.transforms()
        categories = weights.meta["categories"]
        capture = cv2.VideoCapture(str(source_path))
        if not capture.isOpened():
            raise RuntimeError(f"Could not open video: {source_path}")
        results = []
        try:
            for scene_index, scene in enumerate(scene_payload.get("scenes", []), start=1):
                start, end = float(scene["start_seconds"]), float(scene["end_seconds"])
                clip_results = []
                for clip_index, timestamps in enumerate(
                    clip_sample_times(start, end, clip_seconds=clip_seconds, clips=clips_per_scene), start=1
                ):
                    frames = []
                    for timestamp in timestamps:
                        capture.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000.0)
                        ok, frame = capture.read()
                        if ok:
                            frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                    if len(frames) != len(timestamps):
                        continue
                    frame_tensor = torch.from_numpy(np.stack(frames))
                    video_tensor = preprocess(frame_tensor).unsqueeze(0)
                    with torch.inference_mode():
                        probabilities = model(video_tensor).softmax(dim=1)[0]
                    values, indices = torch.topk(probabilities, k=min(top_k, len(categories)))
                    clip_results.append({
                        "clip": clip_index,
                        "start_seconds": timestamps[0],
                        "end_seconds": timestamps[-1],
                        "predictions": [
                            {"label": categories[int(idx)], "score": round(float(value), 5)}
                            for value, idx in zip(values, indices)
                        ],
                    })
                aggregate: dict[str, list[float]] = {}
                for clip in clip_results:
                    for prediction in clip["predictions"]:
                        aggregate.setdefault(str(prediction["label"]), []).append(float(prediction["score"]))
                scene_actions = [
                    {"label": label, "clips_present": len(scores), "average_score": round(sum(scores) / len(scores), 5)}
                    for label, scores in aggregate.items()
                ]
                scene_actions.sort(key=lambda item: (-item["clips_present"], -item["average_score"], item["label"]))
                results.append({
                    "scene": int(scene.get("scene", scene_index)),
                    "start_seconds": start,
                    "end_seconds": end,
                    "actions": scene_actions[:top_k],
                    "clips": clip_results,
                })
        finally:
            capture.release()
    except Exception as exc:
        raise RuntimeError(f"Temporal action recognition failed: {exc}") from exc

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "recognized-actions.json"
    output_path.write_text(json.dumps({
        "method": "TorchVision R3D-18 video classification pretrained on Kinetics-400",
        "model": "torchvision.models.video.r3d_18",
        "clip_seconds": clip_seconds,
        "clips_per_scene": clips_per_scene,
        "temporal_action_recognition": True,
        "limitations": "Predictions classify short sampled frame sequences and can be wrong, especially for actions outside the training label set. They are not calibrated confidence values or proof that an action occurred. Short or sparse clips may be difficult to classify; review timestamps and predictions before editing.",
        "scene_count": len(results),
        "scenes": results,
    }, indent=2) + "\n", encoding="utf-8")
    return output_path
