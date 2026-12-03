from synora.gates.mutation import added_lines, generate, mutants_for

PATCH = """\
diff --git a/src/pkg/core.py b/src/pkg/core.py
--- a/src/pkg/core.py
+++ b/src/pkg/core.py
@@ -1,2 +1,9 @@
 import typing as t
+
+
+def clamp(value: int, low: int = 0, high: int = 10) -> int:
+    \"\"\"Keep value within low and high.\"\"\"
+    if value < low or value > high:
+        return low if value < low else high
+    return value * 1
 X = 1
diff --git a/tests/test_core.py b/tests/test_core.py
--- a/tests/test_core.py
+++ b/tests/test_core.py
@@ -1 +1,2 @@
 import pkg
+X = 2
"""

SOURCE = """\
import typing as t


def clamp(value: int, low: int = 0, high: int = 10) -> int:
    \"\"\"Keep value within low and high.\"\"\"
    if value < low or value > high:
        return low if value < low else high
    return value * 1
X = 1
"""


def test_added_lines_tracks_new_file_line_numbers_under_src_only():
    assert added_lines(PATCH) == {"src/pkg/core.py": {2, 3, 4, 5, 6, 7, 8}}


def test_mutants_touch_only_added_lines_and_skip_docstrings_and_annotations():
    mutants = mutants_for("src/pkg/core.py", SOURCE, {4, 5, 6, 7, 8})
    assert {m.line for m in mutants} <= {4, 6, 7, 8}
    assert not any("Keep value" in m.original for m in mutants)
    operators = {m.operator for m in mutants}
    assert {"relational", "logical", "condition-negated", "constant", "arithmetic"} <= operators
    assert "return-value" in operators
    for mutant in mutants:
        compile(mutant.source, "core.py", "exec")
        assert mutant.source != SOURCE
        assert mutant.source.splitlines()[-1] == "X = 1"


def test_mutant_changes_exactly_one_span():
    mutants = mutants_for("src/pkg/core.py", SOURCE, {8})
    arithmetic = [m for m in mutants if m.operator == "arithmetic"]
    assert len(arithmetic) == 1
    assert "    return (value / 1)\n" in arithmetic[0].source


def test_generate_numbers_mutants_and_respects_limit():
    every = generate({"src/pkg/core.py": SOURCE}, PATCH)
    assert [m.id for m in every[:3]] == ["m001", "m002", "m003"]
    few = generate({"src/pkg/core.py": SOURCE}, PATCH, limit=4)
    assert len(few) == 4 and len({m.source for m in few}) == 4
