import json

from autocreator.moments import find_moments, rank_moments


def test_rank_moments_prefers_speech_rich_scene_aligned_windows() -> None:
    scenes = [
        {"scene": 1, "start_seconds": 0.0, "end_seconds": 10.0},
        {"scene": 2, "start_seconds": 10.0, "end_seconds": 20.0},
        {"scene": 3, "start_seconds": 20.0, "end_seconds": 30.0},
    ]
    transcript = [
        {"start": 1.0, "end": 8.0, "text": "This is a useful opening"},
        {"start": 11.0, "end": 18.0, "text": "Here is the main point"},
        {"start": 21.0, "end": 28.0, "text": "And the final takeaway"},
    ]

    ranked = rank_moments(scenes, transcript, min_seconds=15, max_seconds=30)

    assert ranked
    assert ranked[0]["start_seconds"] == 0.0
    assert ranked[0]["end_seconds"] == 30.0
    assert ranked[0]["speech_coverage"] == 0.7
    assert "main point" in ranked[0]["transcript"]
    assert ranked[0]["scoring"].startswith("duration_fit")


def test_rank_moments_rejects_invalid_ranges() -> None:
    import pytest

    with pytest.raises(ValueError):
        rank_moments([], [], min_seconds=60, max_seconds=15)


def test_find_moments_writes_json(tmp_path) -> None:
    scenes_path = tmp_path / "scenes.json"
    transcript_path = tmp_path / "transcript.json"
    scenes_path.write_text(json.dumps({"scenes": [
        {"scene": 1, "start_seconds": 0, "end_seconds": 15},
        {"scene": 2, "start_seconds": 15, "end_seconds": 30},
    ]}), encoding="utf-8")
    transcript_path.write_text(json.dumps({"segments": [
        {"start": 1, "end": 10, "text": "A sample transcript"},
        {"start": 16, "end": 25, "text": "Another useful sentence"},
    ]}), encoding="utf-8")

    result = find_moments(scenes_path, transcript_path, tmp_path)

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert result.name == "best-moments.json"
    assert payload["semantic_ai_understanding"] is False
    assert payload["candidate_count"] >= 1



def test_visual_captions_contribute_to_moment_score() -> None:
    scenes = [
        {"scene": 1, "start_seconds": 0.0, "end_seconds": 15.0},
        {"scene": 2, "start_seconds": 15.0, "end_seconds": 30.0},
    ]
    transcript = [
        {"start": 1.0, "end": 10.0, "text": "A useful opening"},
        {"start": 16.0, "end": 25.0, "text": "A clear conclusion"},
    ]
    visual = [
        {"scene": 1, "description": "A person speaking to camera"},
        {"scene": 2, "description": "A city skyline at sunset"},
    ]

    without_visual = rank_moments(scenes, transcript, min_seconds=30, max_seconds=30)
    with_visual = rank_moments(
        scenes, transcript, min_seconds=30, max_seconds=30, visual_scenes=visual
    )

    assert with_visual[0]["visual_coverage"] == 1.0
    assert len(with_visual[0]["visual_descriptions"]) == 2
    assert with_visual[0]["score"] > without_visual[0]["score"]
    assert "visual_caption_coverage_10%" in with_visual[0]["scoring"]


def test_find_moments_can_include_visual_manifest(tmp_path) -> None:
    scenes_path = tmp_path / "scenes.json"
    transcript_path = tmp_path / "transcript.json"
    visual_path = tmp_path / "visual-descriptions.json"
    scenes_path.write_text(json.dumps({"scenes": [
        {"scene": 1, "start_seconds": 0, "end_seconds": 15},
        {"scene": 2, "start_seconds": 15, "end_seconds": 30},
    ]}), encoding="utf-8")
    transcript_path.write_text(json.dumps({"segments": [
        {"start": 1, "end": 10, "text": "A sample transcript"},
        {"start": 16, "end": 25, "text": "Another useful sentence"},
    ]}), encoding="utf-8")
    visual_path.write_text(json.dumps({"scenes": [
        {"scene": 1, "description": "A person walking"},
        {"scene": 2, "description": "A mountain landscape"},
    ]}), encoding="utf-8")

    result = find_moments(scenes_path, transcript_path, tmp_path, visual_path=visual_path)
    payload = json.loads(result.read_text(encoding="utf-8"))

    assert payload["visual_captions_included"] is True
    assert payload["moments"][0]["visual_coverage"] == 1.0


def test_short_video_still_produces_a_ranked_moment() -> None:
    scenes = [{"scene": 1, "start_seconds": 0.0, "end_seconds": 8.0}]
    ranked = rank_moments(scenes, [{"start": 1.0, "end": 6.0, "text": "A short test"}])
    assert len(ranked) == 1
    assert ranked[0]["start_seconds"] == 0.0
    assert ranked[0]["end_seconds"] == 8.0
