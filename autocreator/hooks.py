"""Local, transcript-based hook and story-structure suggestions."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Mapping, Sequence

_SENTENCE_END = re.compile(r"(?<=[.!?])\\s+")

def _sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text.strip()) if part.strip()]

def suggest_hooks(moments: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Create editable hook and story-arc drafts from ranked clip transcripts."""
    suggestions = []
    for index, moment in enumerate(moments, start=1):
        transcript = str(moment.get("transcript", "")).strip()
        sentences = _sentences(transcript)
        if not sentences:
            continue
        first = sentences[0]
        last = sentences[-1]
        question = next((item for item in sentences if "?" in item), None)
        hooks = [
            {"style": "direct", "text": first},
            {"style": "curiosity", "text": f"Here is what you need to know: {first}"},
        ]
        if question:
            hooks.insert(0, {"style": "question", "text": question})
        suggestions.append({
            "moment_rank": index,
            "start_seconds": moment.get("start_seconds"),
            "end_seconds": moment.get("end_seconds"),
            "source_transcript": transcript,
            "hook_options": hooks[:3],
            "story_structure": {
                "hook": first,
                "context": "Use the middle of the selected clip to explain or develop the opening.",
                "payoff": last,
            },
            "caption_draft": f"{first} {last}".strip(),
            "requires_creator_review": True,
        })
    return suggestions

def write_hook_suggestions(moments_path: str | Path, output_dir: str | Path) -> Path:
    payload = json.loads(Path(moments_path).read_text(encoding="utf-8"))
    suggestions = suggest_hooks(payload.get("moments", []))
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / "hook-suggestions.json"
    output_path.write_text(json.dumps({
        "method": "local transcript templates",
        "language_model_used": False,
        "suggestions": suggestions,
    }, indent=2) + "\\n", encoding="utf-8")
    return output_path
