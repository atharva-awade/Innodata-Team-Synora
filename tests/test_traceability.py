from pathlib import Path

import pytest

from synora.gates.traceability import Corpus, trace
from synora.models import Clause, Contract

INSTRUCTION = """# Add a Percent type
Use `click.Percent()`. Values like 45% become 0.45.
Out of range values fail with "must be between 0% and 100%".
"""


@pytest.fixture
def corpus(tmp_path: Path) -> Corpus:
    (tmp_path / "src" / "click").mkdir(parents=True)
    (tmp_path / "src" / "click" / "core.py").write_text(
        "def command(): ...\ndef echo(message): ...\n"
        "def option(*names, type=None, default=None):\n"
        "    raise UsageError(f'Invalid value for {name!r}: {message}')\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "conftest.py").write_text("def runner(): ...\n", encoding="utf-8")
    return Corpus(tmp_path, "click")


def _contract() -> Contract:
    return Contract(
        slug="percent",
        title="Percent",
        axis="value-conversion",
        summary="s",
        interface=["click.Percent()"],
        clauses=[Clause(id="C1", text="45% becomes 0.45"), Clause(id="C2", text="range")],
    )


GOOD = """
import click

def test_c1_converts(runner):
    @click.command()
    @click.option("--share", type=click.Percent())
    def cli(share):
        click.echo(share)
    result = runner.invoke(cli, ["--share", "45%"])
    assert result.output == "0.45\\n"

def test_c2_rejects(runner):
    result = runner.invoke(cli, ["--share", "150"])
    assert "Invalid value for '--share'" in result.output
    assert "must be between 0% and 100%" in result.output
"""


def test_clean_tests_trace_both_ways(corpus):
    report = trace(_contract(), INSTRUCTION, GOOD, corpus)
    assert report.ok
    assert report.clause_tests == {"C1": ["test_c1_converts"], "C2": ["test_c2_rejects"]}
    assert report.ungrounded_literals == {}


def test_reports_names_and_messages_the_instruction_never_gives(corpus):
    source = (
        GOOD
        + """
def test_c1_c3_strict(runner):
    from click import PercentFormatter
    click.Percent(strict=True)
    assert "Use a percent sign" in runner.invoke(cli, []).output

def test_helper_without_clause():
    pass
"""
    )
    report = trace(_contract(), INSTRUCTION, source, corpus)
    assert not report.ok
    assert report.unknown == {"test_c1_c3_strict": ["C3"]}
    assert report.untagged == ["test_helper_without_clause"]
    assert report.ungrounded_names == {"test_c1_c3_strict": ["PercentFormatter", "strict"]}
    assert report.ungrounded_literals == {"test_c1_c3_strict": ["Use a percent sign"]}
    feedback = report.feedback()
    assert "PercentFormatter" in feedback and "C3" in feedback


def test_untested_clause_and_top_level_new_import(corpus):
    source = "from click import Percent\n\ndef test_c1_x():\n    assert Percent\n"
    report = trace(_contract(), INSTRUCTION.replace("Percent", "Pct"), source, corpus)
    assert report.untested == ["C2"]
    assert report.ungrounded_names == {"<module>": ["Percent"]}


def test_syntax_error_leaves_every_clause_untested(corpus):
    assert trace(_contract(), INSTRUCTION, "def test_c1_(:\n", corpus).untested == ["C1", "C2"]
