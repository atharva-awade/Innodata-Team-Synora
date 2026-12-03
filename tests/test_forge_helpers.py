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
