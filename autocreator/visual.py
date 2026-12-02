"""Optional local multi-frame visual analysis for video scenes."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Mapping, Sequence


def scene_sample_times(start: float, end: float, samples: int = 3) -> list[float]:
    """Return evenly spaced interior timestamps for a scene."""
    if samples < 1:
        raise ValueError("samples must be at least 1")
    if end <= start:
        return []
    if samples == 1:
        return [round((start + end) / 2.0, 3)]
    return [
        round(start + (end - start) * (index + 1) / (samples + 1), 3)
        for index in range(samples)
    ]


def build_scene_timeline(
    scenes: Sequence[Mapping[str, object]],
    analyze_frame: Callable[[float], Mapping[str, object]],
    samples_per_scene: int = 3,
) -> list[dict[str, object]]:
    """Analyze multiple frames per scene and retain caption and visual-change signals."""
    timeline = []
    for index, scene in enumerate(scenes, start=1):
        start = float(scene["start_seconds"])
        end = float(scene["end_seconds"])
        if end <= start:
            continue
        frames = []
        for timestamp in scene_sample_times(start, end, samples_per_scene):
            result = dict(analyze_frame(timestamp))
            frames.append({
                "timestamp_seconds": timestamp,
                "description": str(result.get("description", "")).strip(),
                "change_from_previous": result.get("change_from_previous"),
            })
        captions = [frame["description"] for frame in frames if frame["description"]]
        changes = [
            float(frame["change_from_previous"])
            for frame in frames
            if frame["change_from_previous"] is not None
        ]
        timeline.append({
            "scene": int(scene.get("scene", index)),
            "start_seconds": start,
            "end_seconds": end,
            "description": " ".join(captions),
            "frames": frames,
            "average_visual_change": round(sum(changes) / len(changes), 4) if changes else 0.0,
        })
    return timeline


def describe_scenes(
    source: str | Path,
    scenes_path: str | Path,
    output_dir: str | Path,
    model_id: str = "Salesforce/blip-image-captioning-base",
    samples_per_scene: int = 3,
) -> Path:
    """Caption multiple frames per scene and estimate visual change between samples."""
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Video not found: {source_path}")
    if samples_per_scene < 1:
        raise ValueError("samples_per_scene must be at least 1")
    scene_payload = json.loads(Path(scenes_path).read_text(encoding="utf-8"))
    try:
        import cv2
        from PIL import Image
        from transformers import pipeline
    except ImportError as exc:
        raise RuntimeError(
            'Visual descriptions require the captioning extra. Install it with: pip install -e ".[vision,captioning]"'
        ) from exc

    try:
        captioner = pipeline("image-to-text", model=model_id, device=-1)
        capture = cv2.VideoCapture(str(source_path))
        if not capture.isOpened():
            raise RuntimeError(f"Could not open video: {source_path}")
        previous_gray = None

        def analyze_frame(timestamp: float) -> Mapping[str, object]:
            nonlocal previous_gray
            capture.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000.0)
            ok, frame = capture.read()
            if not ok:
                return {"description": "Frame unavailable at sampled timestamp.", "change_from_previous": None}
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            change = None
            if previous_gray is not None and previous_gray.shape == gray.shape:
                change = float(cv2.absdiff(previous_gray, gray).mean() / 255.0)
            previous_gray = gray
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            generated = captioner(Image.fromarray(rgb), max_new_tokens=40)
            description = str(generated[0].get("generated_text", "")) if generated else ""
            return {"description": description, "change_from_previous": change}

        try:
            timeline = build_scene_timeline(
                scene_payload.get("scenes", []), analyze_frame, samples_per_scene
            )
        finally:
            capture.release()
    except Exception as exc:
        raise RuntimeError(f"Visual scene description failed: {exc}") from exc

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "visual-descriptions.json"
    output_path.write_text(json.dumps({
        "method": "local BLIP multi-frame captioning plus normalized frame-difference signal",
        "model": model_id,
        "samples_per_scene": samples_per_scene,
        "limitations": "Frame differences are a coarse visual-change proxy, not action recognition. Captions describe sampled stills and may miss events between frames and broader story context.",
        "scene_count": len(timeline),
        "scenes": timeline,
    }, indent=2) + "\n", encoding="utf-8")
    return output_path
