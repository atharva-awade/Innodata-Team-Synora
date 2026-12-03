from pathlib import Path

from synora.authoring.authors import Edit
from synora.workspace import Workspace


def _tree(root: Path) -> Path:
    (root / "src" / "pkg").mkdir(parents=True)
    (root / "src" / "pkg" / "core.py").write_text("A = 1\nB = 2\nB = 2\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_core.py").write_text("def test_a(): pass\n", encoding="utf-8")
    return root


def test_apply_edits_and_diff(tmp_path):
    ws = Workspace(_tree(tmp_path / "src-tree"), tmp_path / "ws")
    problems = ws.apply(
        [
            Edit(file="src/pkg/core.py", search="A = 1\n", replace="A = 10\n"),
            Edit(file="src/pkg/extra.py", search="", replace="C = 3\n"),
        ]
    )
    assert problems == []
    assert ws.changed_files() == ["src/pkg/core.py", "src/pkg/extra.py"]
    diff = ws.diff()
    assert "-A = 1" in diff and "+A = 10" in diff and "+C = 3" in diff


def test_apply_reports_every_problem_and_changes_nothing_for_them(tmp_path):
    ws = Workspace(_tree(tmp_path / "src-tree"), tmp_path / "ws")
    problems = ws.apply(
        [
            Edit(file="src/pkg/core.py", search="B = 2\n", replace="B = 3\n"),
            Edit(file="src/pkg/missing.py", search="x", replace="y"),
            Edit(file="src/pkg/core.py", search="", replace="overwrite"),
            Edit(file="tests/test_core.py", search="pass", replace="assert 0"),
            Edit(file="../escape.py", search="", replace="x"),
        ]
    )
    assert [p.split(":")[0] for p in problems] == [f"edit {n}" for n in range(1, 6)]
    assert "matches 2 times (lines 2, 3)" in problems[0]
    assert ws.diff() == ""


def test_reset_discards_edits_and_new_files(tmp_path):
    ws = Workspace(_tree(tmp_path / "src-tree"), tmp_path / "ws")
    ws.apply([Edit(file="src/pkg/new.py", search="", replace="N = 1\n")])
    ws.reset()
    assert ws.diff() == ""
    assert not (ws.folder / "src" / "pkg" / "new.py").exists()


def test_replace_once_absorbs_whitespace_drift_but_never_guesses():
    from synora.workspace import replace_once

    text = "def f():\n    return 1   \n\n\ndef g():\n    return 2\n"
    updated, problem = replace_once(text, "\ndef f():\n    return 1\n", "def f():\n    return 9\n")
    assert problem == ""
    assert updated == "def f():\n    return 9\n\n\ndef g():\n    return 2\n"

    twice = "x = 1  \nx = 1\n"
    assert replace_once(twice, "x = 1\n\n", "y")[1].startswith("matches 2 times")

    _, problem = replace_once(text, "def h():\n", "")
    assert problem.startswith("matches 0 times; the closest line in the file is")


def test_prune_tests_removes_named_functions_with_decorators():
    from synora.gates.execution import prune_tests

    source = (
        "import pytest\n\n\n"
        "def test_guard_a():\n    assert 1\n\n\n"
        "@pytest.mark.parametrize('x', [1, 2])\ndef test_guard_b(x):\n    assert x\n"
    )
    pruned = prune_tests(source, {"test_guard_b"})
    assert "test_guard_b" not in pruned and "parametrize" not in pruned
    assert "def test_guard_a" in pruned
    assert prune_tests(source, {"test_guard_a", "test_guard_b"}) == ""
