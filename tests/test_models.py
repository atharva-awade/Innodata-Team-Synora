import pytest
from pydantic import ValidationError

from synora.models import Clause, Contract, TestFile


def test_contract_rejects_duplicate_clause_ids():
    with pytest.raises(ValidationError):
        Contract(
            slug="dup-clauses",
            title="t",
            axis="a",
            summary="s",
            clauses=[Clause(id="C1", text="a"), Clause(id="C1", text="b")],
        )


@pytest.mark.parametrize("slug", ["Bad", "x", "has space", "-lead"])
def test_contract_slug_is_kebab_case(slug):
    with pytest.raises(ValidationError):
        Contract(slug=slug, title="t", axis="a", summary="s", clauses=[Clause(id="C1", text="a")])


def test_clause_ids_are_numbered():
    with pytest.raises(ValidationError):
        Clause(id="R1", text="x")


def test_test_file_names_are_pytest_modules():
    with pytest.raises(ValidationError):
        TestFile(name="feature.py", content="")
