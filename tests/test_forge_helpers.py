from synora.authoring.authors import Candidate
from synora.forge import _names_exist, clause_tags, untested_clauses
from synora.models import Clause, Contract

SOURCE = """
def test_c1_accepts_suffix():
    pass

def test_c2_c3_rejects_out_of_range():
    pass

def test_c10_handles_many():
    pass

def test_unrelated():
    pass

def helper_c4_():
    pass
"""


def _contract(*ids: str) -> Contract:
    return Contract(
        slug="demo",
        title="Demo",
        axis="value-conversion",
        summary="s",
        clauses=[Clause(id=i, text=f"clause {i}") for i in ids],
    )


def test_clause_tags_reads_ids_from_test_names():
    assert clause_tags(SOURCE) == {
        "test_c1_accepts_suffix": ["C1"],
        "test_c2_c3_rejects_out_of_range": ["C2", "C3"],
        "test_c10_handles_many": ["C10"],
    }


def test_untested_clauses_lists_clauses_without_a_named_test():
    assert untested_clauses(_contract("C1", "C2", "C4"), SOURCE) == ["C4"]


def test_untested_clauses_treats_unparseable_source_as_untested():
    assert untested_clauses(_contract("C1", "C2"), "def broken(:\n") == ["C1", "C2"]


def _candidate(title: str, behaviour: str) -> Candidate:
    return Candidate(
        slug="x",
        title=title,
        user_story="u",
        behaviour=behaviour,
        extension_point="ParamType",
        touched_symbols=[],
        why_new="w",
        estimated_lines=40,
    )


def test_names_exist_flags_a_proposal_that_only_names_existing_classes():
    exports = {"IntRange", "Choice"}
    assert _names_exist(_candidate("Make `IntRange` smarter", "uses `IntRange`"), exports)
    assert not _names_exist(
        _candidate("Add `Percent`", "a `Percent` type like `IntRange`"), exports
    )


def test_stale_clauses_need_two_rounds_and_leave_three_clauses():
    from types import SimpleNamespace

    from synora.authoring.authors import TestDraft
    from synora.forge import Factory
    from synora.gates.execution import ExecutionVerdict, SuiteOutcome
    from synora.models import Clause, Contract

    contract = Contract(
        slug="demo-feature",
        title="Demo",
        axis="parsing-rules",
        summary="s",
        clauses=[Clause(id=f"C{n}", text=f"rule {n}") for n in range(1, 5)],
    )
    module = "def test_c1_new():\n    pass\n\n\ndef test_c2_old():\n    pass\n"
    tests = TestDraft(feature_module=module, guard_module="")
    ids = ["tests/test_feature_demo.py::test_c1_new", "tests/test_feature_demo.py::test_c2_old"]
    verdict = ExecutionVerdict(
        ok=False, fail_to_pass=[], pass_to_pass=[], problems=[], feature_ids=ids, guard_ids=[]
    )
    base = SuiteOutcome(
        label="base", applied_patch=False, seed=None, outcomes={ids[0]: "failed", ids[1]: "passed"}
    )
    fake = SimpleNamespace(manifest=SimpleNamespace(retire_stale_clauses=True))
    rounds: dict[str, int] = {}
    assert Factory._stale_clauses(fake, contract, tests, verdict, base, rounds) == []
    assert Factory._stale_clauses(fake, contract, tests, verdict, base, rounds) == ["C2"]

    fake.manifest.retire_stale_clauses = False
    assert Factory._stale_clauses(fake, contract, tests, verdict, base, {"C2": 5}) == []


def test_node_ids_ignore_tests_a_module_no_longer_defines():
    from synora.gates.execution import node_ids
    from synora.models import TestFile

    outcomes = {
        "tests/test_feature_x.py::test_c1_a": "passed",
        "tests/test_feature_x.py::test_c2_b[1]": "passed",
        "tests/test_other.py::test_z": "passed",
    }
    files = [TestFile(name="test_feature_x.py", content="def test_c2_b(x):\n    pass\n")]
    assert node_ids(files, outcomes) == ["tests/test_feature_x.py::test_c2_b[1]"]
