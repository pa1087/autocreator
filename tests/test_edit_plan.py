import json

import pytest

from autocreator.edit_plan import build_edit_decision_list, create_edit_decision_list


def test_builds_sorted_non_overlapping_reviewable_timeline() -> None:
    moments = [
        {"start_seconds": 20, "end_seconds": 40, "score": 90, "transcript": "second"},
        {"start_seconds": 0, "end_seconds": 25, "score": 95, "transcript": "first"},
        {"start_seconds": 45, "end_seconds": 65, "score": 80, "transcript": "third"},
    ]
    actions = [{"start_seconds": 0, "end_seconds": 30, "actions": [
        {"label": "dancing", "average_score": 0.8}
    ]}]
    result = build_edit_decision_list(moments, actions, limit=3, target_duration=60)

    assert result["requires_human_review"] is True
    assert result["clip_count"] == 2
    assert [clip["source_start_seconds"] for clip in result["clips"]] == [0.0, 45.0]
    assert result["clips"][0]["recognized_actions"][0]["label"] == "dancing"
    assert result["planned_duration_seconds"] == 45.0


def test_skips_invalid_and_over_budget_ranges() -> None:
    moments = [
        {"start_seconds": -2, "end_seconds": 10, "score": 100},
        {"start_seconds": 0, "end_seconds": 20, "score": 90},
        {"start_seconds": 30, "end_seconds": 60, "score": 80},
    ]
    result = build_edit_decision_list(moments, target_duration=25)
    assert result["clip_count"] == 1
    assert result["clips"][0]["source_start_seconds"] == 0.0


@pytest.mark.parametrize("limit,budget", [(0, 10), (1, 0)])
def test_rejects_invalid_limits(limit, budget) -> None:
    with pytest.raises(ValueError):
        build_edit_decision_list([], limit=limit, target_duration=budget)


def test_writes_edit_decision_list(tmp_path) -> None:
    moments = tmp_path / "best-moments.json"
    moments.write_text(json.dumps({"moments": [
        {"start_seconds": 2, "end_seconds": 18, "score": 75, "transcript": "hello"}
    ]}), encoding="utf-8")
    output = create_edit_decision_list(moments, tmp_path, limit=1)
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert output.name == "edit-decision-list.json"
    assert payload["clips"][0]["source_start_seconds"] == 2.0
