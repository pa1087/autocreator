"""Optional local image captioning for representative video frames."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Mapping, Sequence


def build_visual_descriptions(
    scenes: Sequence[Mapping[str, object]],
    caption_frame: Callable[[float], str],
) -> list[dict[str, object]]:
    """Caption one midpoint frame per scene using the supplied local captioner."""
    results = []
    for scene in scenes:
        start = float(scene["start_seconds"])
        end = float(scene["end_seconds"])
        if end <= start:
            continue
        timestamp = round((start + end) / 2.0, 3)
        description = str(caption_frame(timestamp)).strip()
        results.append({
            "scene": int(scene.get("scene", len(results) + 1)),
            "timestamp_seconds": timestamp,
            "description": description,
        })
    return results


def describe_scenes(
    source: str | Path,
    scenes_path: str | Path,
    output_dir: str | Path,
    model_id: str = "Salesforce/blip-image-captioning-base",
) -> Path:
    """Run BLIP image captioning locally on one sampled frame per detected scene."""
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Video not found: {source_path}")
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

        def caption_frame(timestamp: float) -> str:
            capture.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000.0)
            ok, frame = capture.read()
            if not ok:
                return "Frame unavailable at sampled timestamp."
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = Image.fromarray(rgb)
            generated = captioner(image, max_new_tokens=40)
            return str(generated[0].get("generated_text", "")) if generated else ""

        try:
            descriptions = build_visual_descriptions(scene_payload.get("scenes", []), caption_frame)
        finally:
            capture.release()
    except Exception as exc:
        raise RuntimeError(f"Visual scene description failed: {exc}") from exc

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "visual-descriptions.json"
    output_path.write_text(json.dumps({
        "method": "local BLIP image captioning",
        "model": model_id,
        "semantic_understanding_limitations": "Descriptions use one sampled frame per scene and may miss motion, context, and events between frames.",
        "scene_count": len(descriptions),
        "scenes": descriptions,
    }, indent=2) + "\n", encoding="utf-8")
    return output_path
