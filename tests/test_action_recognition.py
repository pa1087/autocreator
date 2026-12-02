import pytest

from autocreator.action_recognition import clip_sample_times, rank_action_scores, recognize_video_actions


def test_clip_sample_times_are_ordered_and_inside_scene() -> None:
    clips = clip_sample_times(0, 10, frames=4, clip_seconds=2, clips=2)
    assert clips == [[2.0, 2.667, 3.333, 4.0], [6.0, 6.667, 7.333, 8.0]]


def test_clip_sample_times_shorten_to_scene_duration() -> None:
    assert clip_sample_times(1, 1.5, frames=3, clip_seconds=2) == [[1.0, 1.25, 1.5]]
    assert clip_sample_times(2, 2, frames=3) == []


def test_clip_sample_times_validates_configuration() -> None:
    with pytest.raises(ValueError):
        clip_sample_times(0, 1, frames=1)


def test_rank_action_scores_sorts_descending() -> None:
    assert rank_action_scores([
        {"label": "walking", "score": 0.2},
        {"label": "running", "score": 0.9},
    ]) == [
        {"label": "running", "score": 0.9},
        {"label": "walking", "score": 0.2},
    ]


def test_action_recognition_rejects_missing_video(tmp_path) -> None:
    scenes = tmp_path / "scenes.json"
    scenes.write_text('{"scenes": []}', encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        recognize_video_actions(tmp_path / "missing.mp4", scenes, tmp_path)
