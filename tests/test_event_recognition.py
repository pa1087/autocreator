import pytest

from autocreator.event_recognition import rank_frame_labels, recognize_scene_events


def test_rank_frame_labels_sorts_by_score_and_is_stable() -> None:
    assert rank_frame_labels([
        {"label": "walking", "score": 0.4},
        {"label": "singing", "score": 0.8},
        {"label": "dancing", "score": 0.8},
    ], limit=2) == [
        {"label": "dancing", "score": 0.8},
        {"label": "singing", "score": 0.8},
    ]


def test_rank_frame_labels_rejects_invalid_limit() -> None:
    with pytest.raises(ValueError, match="limit"):
        rank_frame_labels([], limit=0)


def test_event_recognition_rejects_missing_video(tmp_path) -> None:
    scenes = tmp_path / "scenes.json"
    scenes.write_text('{"scenes": []}', encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        recognize_scene_events(tmp_path / "missing.mp4", scenes, tmp_path)
