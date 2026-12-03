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
    assert "matches 2 times" in problems[0]
    assert ws.diff() == ""


def test_reset_discards_edits_and_new_files(tmp_path):
    ws = Workspace(_tree(tmp_path / "src-tree"), tmp_path / "ws")
    ws.apply([Edit(file="src/pkg/new.py", search="", replace="N = 1\n")])
    ws.reset()
    assert ws.diff() == ""
    assert not (ws.folder / "src" / "pkg" / "new.py").exists()
