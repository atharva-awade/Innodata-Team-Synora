from synora.authoring.authors import _slug, render_instruction
from synora.models import Clause, Contract, Example


def test_render_instruction_numbers_requirements_in_clause_order():
    contract = Contract(
        slug="percent",
        title="Add a Percent parameter type",
        axis="value-conversion",
        summary="Convert percentages to fractions.",
        interface=["click.Percent()"],
        clauses=[
            Clause(id="C1", text="45% converts to 0.45."),
            Clause(id="C2", kind="must_not", text="Values above 100 are not accepted."),
        ],
        examples=[Example(title="On the command line", language="console", code="$ app 45%\n")],
        non_goals=["Locale-aware parsing."],
    )
    text = render_instruction(contract, "Percent values are common in CLIs.")
    assert text.startswith("# Add a Percent parameter type\n\nPercent values are common")
    assert "1. 45% converts to 0.45.\n2. Values above 100 are not accepted." in text
    assert "- `click.Percent()`" in text
    assert "```console\n$ app 45%\n```" in text
    assert "- Locale-aware parsing." in text
    assert "C1" not in text and "test_" not in text


def test_slug_is_kebab_case_and_bounded():
    assert _slug("Add a `Percent` Type!") == "add-a-percent-type"
    assert len(_slug("x" * 80)) == 40
    assert _slug("!!!") == "feature"
