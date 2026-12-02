from autocreator.activity import detect_visual_activity


def test_detect_visual_activity_returns_high_change_intervals():
    scenes = [{
        "scene": 1,
        "start_seconds": 0,
        "frames": [
            {"timestamp_seconds": 2, "change_from_previous": None, "description": "street"},
            {"timestamp_seconds": 4, "change_from_previous": 0.12, "description": "person running"},
            {"timestamp_seconds": 6, "change_from_previous": 0.02, "description": "building"},
        ],
    }]

    events = detect_visual_activity(scenes, change_threshold=0.08)

    assert len(events) == 1
    assert events[0]["type"] == "high_visual_change"
    assert events[0]["start_seconds"] == 2
    assert events[0]["end_seconds"] == 4
    assert events[0]["frame_description"] == "person running"


def test_detect_visual_activity_validates_threshold():
    import pytest

    with pytest.raises(ValueError):
        detect_visual_activity([], change_threshold=1.5)
