from pathlib import Path

import pytest

from autocreator.scenes import build_scene_records


def test_build_scene_records_creates_durations_and_indexes() -> None:
    records = build_scene_records([(0, 2.25), (2.25, 5)])

    assert records == [
        {"scene": 1, "start_seconds": 0.0, "end_seconds": 2.25, "duration_seconds": 2.25},
        {"scene": 2, "start_seconds": 2.25, "end_seconds": 5.0, "duration_seconds": 2.75},
    ]


def test_build_scene_records_skips_invalid_ranges() -> None:
    assert build_scene_records([(1, 1), (3, 2)]) == []


def test_detect_scenes_rejects_missing_video(tmp_path: Path) -> None:
    from autocreator.scenes import detect_scenes

    with pytest.raises(FileNotFoundError):
        detect_scenes(tmp_path / "missing.mp4", tmp_path / "out")
