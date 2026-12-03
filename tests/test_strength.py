from synora.authoring.authors import Edit
from synora.forge import apply_in_memory
from synora.gates.strength import StrengthReport, VariantResult, patch_coverage

PATCH = """\
--- a/src/pkg/core.py
+++ b/src/pkg/core.py
@@ -1,1 +1,4 @@
 A = 1
+def f(x):
+    if x:
+        return 1
"""


def test_patch_coverage_counts_only_added_executable_lines():
    measured = {"src/pkg/core.py": {"executed": [1, 2, 3], "missing": [4]}}
    coverage = patch_coverage(PATCH, measured)
    assert (coverage.executable, coverage.covered) == (3, 2)
    assert coverage.missed == {"src/pkg/core.py": [4]}
    assert round(coverage.ratio, 2) == 0.67


def _variant(i, status, triage=""):
    return VariantResult(
        id=f"m{i}", kind="mutant", file="f.py", operator="constant", status=status, triage=triage
    )


def test_scores_set_aside_equivalent_and_outside_contract_mutants():
    report = StrengthReport(
        coverage=patch_coverage(PATCH, {}),
        variants=[
            _variant(1, "killed"),
            _variant(2, "killed"),
            _variant(3, "survived", "equivalent"),
            _variant(4, "survived", "outside-contract"),
            _variant(5, "survived", "missing-test"),
        ],
    )
    assert report.raw_mutation_score == 0.4
    assert round(report.mutation_score, 3) == 0.667
    assert [v.id for v in report.survivors] == ["m5"]


def test_apply_in_memory_returns_only_changed_files():
    sources = {"src/a.py": "x = 1\n", "src/b.py": "y = 2\n"}
    files, problems = apply_in_memory(
        sources,
        [
            Edit(file="src/a.py", search="x = 1", replace="x = 2"),
            Edit(file="src/b.py", search="nope", replace="y"),
            Edit(file="src/c.py", search="z", replace="w"),
        ],
    )
    assert files == {"src/a.py": "x = 2\n"}
    assert len(problems) == 2 and "matches 0 times" in problems[0]
