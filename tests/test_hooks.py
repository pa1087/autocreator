import json

from autocreator.hooks import suggest_hooks, write_hook_suggestions

def test_suggest_hooks_builds_question_hook_and_story_arc() -> None:
    moments = [{
        "start_seconds": 3.0,
        "end_seconds": 24.0,
        "transcript": "Have you tried this? It saves time. That is the result!",
    }]

    result = suggest_hooks(moments)

    assert result[0]["hook_options"][0] == {"style": "question", "text": "Have you tried this?"}
    assert result[0]["story_structure"]["hook"] == "Have you tried this?"
    assert result[0]["story_structure"]["payoff"] == "That is the result!"
    assert result[0]["requires_creator_review"] is True

def test_write_hook_suggestions_creates_json(tmp_path) -> None:
    moments_path = tmp_path / "best-moments.json"
    moments_path.write_text(json.dumps({"moments": [{
        "start_seconds": 0, "end_seconds": 20, "transcript": "A useful opening. A clear payoff."
    }]}), encoding="utf-8")

    output = write_hook_suggestions(moments_path, tmp_path)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert output.name == "hook-suggestions.json"
    assert payload["language_model_used"] is False
    assert len(payload["suggestions"]) == 1