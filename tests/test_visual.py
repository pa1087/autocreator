import json

from autocreator.visual import build_visual_descriptions, describe_scenes


def test_build_visual_descriptions_samples_scene_midpoints() -> None:
    scenes = [
        {"scene": 1, "start_seconds": 0.0, "end_seconds": 8.0},
        {"scene": 2, "start_seconds": 8.0, "end_seconds": 14.0},
    ]
    seen = []

    def caption(timestamp: float) -> str:
        seen.append(timestamp)
        return f"Frame at {timestamp}"

    result = build_visual_descriptions(scenes, caption)

    assert seen == [4.0, 11.0]
    assert result[0]["description"] == "Frame at 4.0"
    assert result[1]["scene"] == 2


def test_build_visual_descriptions_skips_invalid_scenes() -> None:
    assert build_visual_descriptions(
        [{"scene": 1, "start_seconds": 2, "end_seconds": 2}],
        lambda _timestamp: "unused",
    ) == []


def test_describe_scenes_rejects_missing_video(tmp_path) -> None:
    import pytest

    scenes = tmp_path / "scenes.json"
    scenes.write_text(json.dumps({"scenes": []}), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        describe_scenes(tmp_path / "missing.mp4", scenes, tmp_path)
