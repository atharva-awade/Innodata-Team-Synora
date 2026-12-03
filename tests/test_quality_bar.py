"""The quality bar: recorded runs keep their old bar, new runs get the strict one."""

import json
from types import SimpleNamespace

from synora.authoring import prompts
from synora.authoring.authors import Authors, Candidate, CandidateList
from synora.forge import (
    STRICT_BAR,
    QualityBar,
    RunManifest,
    bar_misses,
    library_lines,
    shortfalls,
    strictest,
)
from synora.gates.strength import PatchCoverage, StrengthReport, VariantResult

PATCH = """\
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -10,2 +10,8 @@
 class Old:
+
+    # a comment
+    def new(self):
+        return 1
+
+    x = 2
--- a/tests/test_x.py
+++ b/tests/test_x.py
@@ -1,1 +1,2 @@
+def test_x(): pass
"""


def _variant(n: int, kind: str, status: str, triage: str = "") -> VariantResult:
    return VariantResult(
        id=f"{kind[0]}{n}", kind=kind, file="src/click/types.py", operator="op",
        status=status, triage=triage,
    )  # fmt: skip


def _strength(killed: int, survived: int, decoys: tuple[int, int], covered: int) -> StrengthReport:
    variants = [_variant(n, "mutant", "killed") for n in range(killed)]
    variants += [_variant(n, "mutant", "survived", "missing-test") for n in range(survived)]
    variants += [_variant(n, "decoy", "killed") for n in range(decoys[0])]
    variants += [_variant(n, "decoy", "survived") for n in range(decoys[1] - decoys[0])]
    return StrengthReport(coverage=PatchCoverage(executable=10, covered=covered), variants=variants)


def test_library_lines_skips_blanks_comments_and_tests():
    assert library_lines(PATCH) == 3


def test_recorded_manifests_keep_the_old_bar():
    old = {
        "run_id": "r1",
        "target": "click",
        "base_commit": "c",
        "upstream_commit": "u",
        "models": {},
        "axes": [],
        "created": "2026-01-01T00:00:00+00:00",
    }
    manifest = RunManifest.model_validate_json(json.dumps(old))
    assert manifest.bar == QualityBar(mutation_floor=0.6)
    assert manifest.ambition == "standard"


def test_old_bar_reads_as_the_old_mutation_floor():
    weak = _strength(killed=5, survived=5, decoys=(1, 5), covered=2)
    assert shortfalls(QualityBar(), weak) == ["tests miss too many broken implementations (50%)"]
    fine = _strength(killed=7, survived=3, decoys=(0, 4), covered=0)
    assert shortfalls(QualityBar(), fine) == []


def test_strict_bar_also_needs_coverage_and_decoys():
    report = _strength(killed=7, survived=3, decoys=(3, 5), covered=7)
    assert shortfalls(STRICT_BAR, report) == [
        "tests miss too many broken implementations (70%)",
        "feature tests run only 70% of the patch",
        "tests accept 2 of 5 plausible wrong implementations",
    ]
    assert shortfalls(STRICT_BAR, _strength(9, 1, (4, 5), 8)) == []


def test_a_strength_error_is_the_only_reason_given():
    report = _strength(0, 5, (0, 0), 0)
    report.error = "lab image failed"
    assert shortfalls(STRICT_BAR, report) == ["lab image failed"]


class _Client:
    def __init__(self, candidates):
        self.requests = []
        self.candidates = candidates

    def complete_json(self, request, schema):
        self.requests.append(request)
        return CandidateList(candidates=self.candidates)


def _proposal(slug: str, symbols: list[str]) -> Candidate:
    return Candidate(
        slug=slug, title=slug, user_story="u", behaviour="b", extension_point="e",
        touched_symbols=symbols, why_new="w", estimated_lines=80,
    )  # fmt: skip


def _view():
    files = {"click.core.Option": "src/click/core.py", "click.types.Choice": "src/click/types.py"}
    return SimpleNamespace(
        target=SimpleNamespace(name="click", tag="8.5.1"),
        axis_modules=lambda axis: ["click.core"],
        axis_description=lambda axis: "d",
        exports=lambda: "Option",
        seams_for=lambda modules: "",
        outline=lambda module: "",
        changelog=lambda: "",
        files_for_symbols=lambda names: [files[n] for n in names if n in files],
    )


def test_standard_ideation_sends_the_recorded_prompt_and_order():
    one = _proposal("one-module", ["click.core.Option"])
    two = _proposal("two-modules", ["click.core.Option", "click.types.Choice"])
    client = _Client([one, two])
    authors = Authors(client, {"strong": "m"}, _view())
    assert [c.slug for c in authors.ideate("axis", [])] == ["one-module", "two-modules"]
    assert client.requests[0].system == prompts.IDEATION


def test_hard_ideation_asks_for_more_and_prefers_wider_proposals():
    one = _proposal("one-module", ["click.core.Option"])
    two = _proposal("two-modules", ["click.core.Option", "click.types.Choice"])
    client = _Client([one, two])
    authors = Authors(client, {"strong": "m"}, _view(), ambition="hard")
    assert [c.slug for c in authors.ideate("axis", [])] == ["two-modules", "one-module"]
    assert client.requests[0].system == prompts.IDEATION + prompts.HARD_IDEATION


def test_strictest_takes_the_tighter_value_of_every_check():
    bar = strictest([QualityBar(), QualityBar(coverage_floor=0.9, min_patch_lines=10), STRICT_BAR])
    assert bar.mutation_floor == 0.8 and bar.coverage_floor == 0.9
    assert bar.min_patch_lines == 20 and bar.decoy_floor == 0.8
    assert strictest([]) == QualityBar()


def test_bar_misses_adds_the_patch_size():
    from synora.forge import CandidateResult
    from synora.models import Contract, TaskBundle

    contract = Contract(slug="small-task", title="t", axis="a", summary="s", clauses=[])
    bundle = TaskBundle(contract=contract, instruction="i", patch=PATCH, feature_tests=[])
    result = CandidateResult(
        axis="a", slug="s", title="t", status="accepted", bundle=bundle,
        strength=_strength(9, 1, (5, 5), 9),
    )  # fmt: skip
    assert bar_misses(result, QualityBar()) == []
    assert bar_misses(result, STRICT_BAR) == [
        "the reference patch adds only 3 lines of library code"
    ]
