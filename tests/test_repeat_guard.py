"""Repair feedback that repeats is marked, so a repeat never replays a failed answer."""

from synora.authoring.authors import Edit
from synora.forge import RunManifest, mark_repeat, quote_unmatched


def test_recorded_runs_keep_feedback_unchanged():
    manifest = RunManifest.model_validate(
        {
            "run_id": "r1",
            "target": "pallets/click",
            "base_commit": "c" * 40,
            "upstream_commit": "u" * 40,
            "models": {"strong": "s", "fast": "f"},
            "axes": ["help-output"],
            "created": "2026-12-01T00:00:00+00:00",
        }
    )
    assert manifest.repeat_guard is False


def test_only_repeated_feedback_is_marked():
    sent: list[str] = []
    assert mark_repeat("edit 1 failed", sent, 1) == "edit 1 failed"
    second = mark_repeat("edit 1 failed", sent, 2)
    third = mark_repeat("edit 1 failed", sent, 3)
    assert second.startswith("edit 1 failed") and "Round 2" in second
    assert "Round 3" in third and third != second
    assert mark_repeat("a different failure", sent, 4) == "a different failure"


def test_unmatched_search_text_is_quoted_back():
    edits = [
        Edit(file="src/click/types.py", search="class Fine:\n", replace="x"),
        Edit(file="src/click/types.py", search="#: a paraphrased comment\ndef f():\n", replace="y"),
    ]
    problems = ["edit 2: search text matches 0 times; the closest line in the file is '#: real'"]
    quoted = quote_unmatched(edits, problems)
    assert "Search text of edit 2" in quoted and "#: a paraphrased comment" in quoted
    assert "class Fine" not in quoted
    assert quote_unmatched(edits, ["edit 1: search text matches 2 times"]) == ""
