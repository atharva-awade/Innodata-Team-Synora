"""The whole factory path with scripted authors instead of a model.

Runs real containers: the execution gate twice per round, then the upstream gate
against click main. Opt in with SYNORA_DOCKER_TESTS=1 after `synora baseline`.
"""

import json
import os

import pytest

from synora.authoring.authors import (
    Candidate,
    Edit,
    EditList,
    MutantRuling,
    RefereeVerdict,
    TestDraft,
    TriageList,
)
from synora.forge import Factory, RunManifest
from synora.gates.upstream import upstream_head
from synora.selfcheck import FIXTURE, seed_bundle
from synora.target import CLICK

pytestmark = pytest.mark.skipif(
    os.environ.get("SYNORA_DOCKER_TESTS") != "1", reason="needs Docker and a locked baseline"
)

PERCENT_CLASS = (FIXTURE / "feature.patch").read_text(encoding="utf-8")
PERCENT_CLASS = "\n".join(
    line[1:]
    for line in PERCENT_CLASS.split("+++ b/src/click/types.py", 1)[1].splitlines()
    if line.startswith("+")
)

UNNAMED_TESTS = (FIXTURE / "test_feature_percent.py").read_text(encoding="utf-8")
NAMED_TESTS = UNNAMED_TESTS.replace(
    "def test_percent_converts_to_fraction", "def test_c1_converts_to_fraction"
).replace("def test_percent_rejects_invalid_values", "def test_c2_c3_rejects_invalid_values")
STRONGER_TESTS = NAMED_TESTS.replace('["150", "-1%"', '["150", "100.5", "-1%"')
GUARD_TESTS = """\
import click


def test_guard_float_range_still_converts(runner):
    @click.command()
    @click.option("--x", type=click.FloatRange(0, 1))
    def cli(x):
        click.echo(x)

    assert runner.invoke(cli, ["--x", "0.5"]).output == "0.5\\n"
"""


class ScriptedAuthors:
    """First drafts are wrong in the ways real drafts are, so a repair round runs."""

    def __init__(self):
        self.calls = {"tests": 0, "implement": 0, "referee": 0, "decoy": 0, "triage": 0}

    def contract(self, candidate, axis):
        return seed_bundle().contract

    def background(self, contract):
        return "Command line tools often take a share as a percentage."

    def tests(self, contract, instruction, feedback=""):
        self.calls["tests"] += 1
        if self.calls["tests"] == 1:
            return TestDraft(feature_module=UNNAMED_TESTS, guard_module=GUARD_TESTS)
        if self.calls["tests"] == 2:
            assert "C1" in feedback
            return TestDraft(feature_module=NAMED_TESTS, guard_module=GUARD_TESTS)
        assert "just above 100" in feedback and "line" not in feedback
        return TestDraft(feature_module=STRONGER_TESTS, guard_module=GUARD_TESTS)

    def implement(self, contract, instruction, feedback=""):
        self.calls["implement"] += 1
        anchor = "UUID: t.Final[UUIDParameterType] = UUIDParameterType()\n"
        if self.calls["implement"] == 1:
            anchor = "UUID = UUIDParameterType()\n"
        else:
            assert "does not exist" in feedback or "matches 0 times" in feedback
        return EditList(
            edits=[
                Edit(
                    file="src/click/types.py",
                    search=anchor,
                    replace=f"{anchor}\n\n{PERCENT_CLASS}\n",
                ),
                Edit(
                    file="src/click/__init__.py",
                    search="from .types import ParamType as ParamType\n",
                    replace="from .types import ParamType as ParamType\n"
                    "from .types import Percent as Percent\n",
                ),
            ]
        )

    def decoy(self, contract, clause, sources):
        self.calls["decoy"] += 1
        wrong = {
            "C1": ("return amount / 100", "return amount", "returns 45 instead of 0.45"),
            "C2": ("0 <= amount <= 100", "0 <= amount <= 1000", "accepts up to 1000%"),
            "C3": (
                'self.fail(f"{value!r} is not a valid percentage.", param, ctx)',
                "return 0.0",
                "turns non-numeric text into 0",
            ),
        }[clause]
        return EditList(
            edits=[Edit(file="src/click/types.py", search=wrong[0], replace=wrong[1])],
            notes=wrong[2],
        )

    def triage(self, contract, patch, survivors):
        self.calls["triage"] += 1
        rulings = []
        for mutant in survivors:
            if mutant["to"] == "101":
                rulings.append(
                    MutantRuling(
                        id=mutant["id"],
                        verdict="missing-test",
                        clause="C2",
                        hint="a value just above 100, such as 100.5, must be rejected",
                    )
                )
            else:
                rulings.append(MutantRuling(id=mutant["id"], verdict="outside-contract"))
        return TriageList(rulings=rulings)

    def referee(self, contract, test_source, failure, patch):
        self.calls["referee"] += 1
        return RefereeVerdict(side="implementation", clauses=["C1"], reason="scripted")


def test_factory_repairs_then_accepts(tmp_path, monkeypatch):
    monkeypatch.setattr("synora.forge.RUNS", tmp_path)
    run_dir = tmp_path / "scripted"
    run_dir.mkdir()
    manifest = RunManifest(
        run_id="scripted",
        target=CLICK.name,
        base_commit=CLICK.commit,
        upstream_commit=upstream_head(CLICK),
        models={"strong": "scripted", "fast": "scripted"},
        axes=["value-conversion"],
        created="2026-01-01T00:00:00+00:00",
    )
    (run_dir / "manifest.json").write_text(manifest.model_dump_json(), encoding="utf-8")

    factory = Factory("scripted", "live")
    authors = ScriptedAuthors()
    factory.authors = authors
    candidate = Candidate(
        slug="seed-percent",
        title="Add a Percent parameter type",
        user_story="As a CLI author I want 45% to arrive as 0.45.",
        behaviour="A `Percent` type.",
        extension_point="ParamType",
        touched_symbols=["click.types.ParamType"],
        why_new="Not in 8.5.1.",
        estimated_lines=30,
    )
    result = factory.build("value-conversion", candidate)

    assert result.status == "accepted", result.reason
    assert [r.actions for r in result.rounds] == [
        ["tests revised", "implementation revised"],
        ["tests revised"],
        ["accepted"],
    ]
    assert authors.calls == {"tests": 3, "implement": 2, "referee": 0, "decoy": 6, "triage": 2}

    f2p = result.bundle.fail_to_pass
    assert len(f2p) == 10 and all("test_c" in t for t in f2p)
    assert any("test_guard_float_range_still_converts" in t for t in result.bundle.pass_to_pass)
    assert result.trace.ok and not result.trace.ungrounded_literals

    strength = result.strength
    assert strength.coverage.ratio < 1.0  # the float pass-through and __repr__ stay unexercised
    decoys = strength.of_kind("decoy")
    assert [d.status for d in decoys] == ["killed", "killed", "killed"]
    assert all(d.aligned for d in decoys), "each decoy is caught by a test of its own clause"
    assert strength.mutation_score == 1.0
    assert all(
        v.triage == "outside-contract"
        for v in strength.survivors
        + [v for v in strength.of_kind("mutant") if v.status == "survived"]
    )

    metrics = result.bundle.metrics
    assert metrics["repair_rounds"] == 3 and metrics["decoys_caught_by_own_clause"] == 3
    assert 0 < metrics["mutation_score_raw"] < metrics["mutation_score"] == 1.0
    assert result.upstream.ok and result.upstream.checked == 10

    kinds = [
        json.loads(line)["kind"] for line in (run_dir / "ledger.jsonl").read_text().splitlines()
    ]
    for kind in ("execution_passed", "strength", "order", "upstream", "accepted"):
        assert kind in kinds
