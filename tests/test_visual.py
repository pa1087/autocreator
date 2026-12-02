import json

from autocreator.visual import (
    build_scene_timeline,
    describe_scenes,
    scene_sample_times,
)


def test_scene_sample_times_are_evenly_spaced_inside_scene() -> None:
    assert scene_sample_times(0, 12, 3) == [3.0, 6.0, 9.0]
    assert scene_sample_times(2, 8, 1) == [5.0]
    assert scene_sample_times(4, 4, 3) == []


def test_build_scene_timeline_collects_multiple_frame_descriptions() -> None:
    scenes = [
        {"scene": 1, "start_seconds": 0.0, "end_seconds": 12.0},
    ]
    seen = []

    def analyze(timestamp: float):
        seen.append(timestamp)
        return {
            "description": f"Frame at {timestamp}",
            "change_from_previous": 0.1 if timestamp > 3 else None,
        }

    result = build_scene_timeline(scenes, analyze, samples_per_scene=3)

    assert seen == [3.0, 6.0, 9.0]
    assert len(result[0]["frames"]) == 3
    assert "Frame at 6.0" in result[0]["description"]
    assert result[0]["average_visual_change"] == 0.1


def test_build_scene_timeline_skips_invalid_scenes() -> None:
    assert build_scene_timeline(
        [{"scene": 1, "start_seconds": 2, "end_seconds": 2}],
        lambda _timestamp: {"description": "unused"},
    ) == []


def test_describe_scenes_rejects_missing_video(tmp_path) -> None:
    import pytest

    scenes = tmp_path / "scenes.json"
    scenes.write_text(json.dumps({"scenes": []}), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        describe_scenes(tmp_path / "missing.mp4", scenes, tmp_path)
