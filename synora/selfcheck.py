"""End-to-end self-check of the packaging and validation path.

Uses a fixed fixture (tests/fixtures/seed), not a generated task, so it proves the
plumbing on its own: execution gate, packager, harbor lint, nop and oracle.
The resulting package is written outside tasks/ and is never shipped.
"""

from __future__ import annotations

from pathlib import Path

from synora.baseline import load_baseline
from synora.gates.execution import judge, run_once
from synora.harbor.images import build_environment_image
from synora.harbor.packager import write_task
from synora.harbor.validate import ValidationResult, validate_task
from synora.ledger import Ledger
from synora.models import Clause, Contract, TaskBundle, TestFile
from synora.paths import CACHE, ROOT
from synora.target import CLICK

FIXTURE = ROOT / "tests" / "fixtures" / "seed"


def seed_bundle() -> TaskBundle:
    contract = Contract(
        slug="seed-percent",
        title="Add a Percent parameter type",
        axis="value-conversion",
        summary="A parameter type that turns a percentage into a fraction.",
        interface=["click.Percent()"],
        clauses=[
            Clause(id="C1", text="45% and 45 convert to 0.45; whitespace is ignored."),
            Clause(id="C2", text="Values outside 0 to 100 fail with a usage error, exit code 2."),
            Clause(id="C3", text="Non-numeric text fails with a usage error, exit code 2."),
        ],
    )
    return TaskBundle(
        contract=contract,
        instruction=(FIXTURE / "instruction.md").read_text(encoding="utf-8"),
        patch=(FIXTURE / "feature.patch").read_text(encoding="utf-8"),
        feature_tests=[
            TestFile(
                name="test_feature_percent.py",
                content=(FIXTURE / "test_feature_percent.py").read_text(encoding="utf-8"),
            )
        ],
    )


def run_selfcheck(ledger: Ledger) -> tuple[Path, ValidationResult]:
    baseline = load_baseline(CLICK)
    image = build_environment_image(CLICK)
    bundle = seed_bundle()

    base = run_once(image, bundle, apply_patch=False, label="base")
    patched = run_once(image, bundle, apply_patch=True, label="patched")
    verdict = judge(bundle, base, patched, baseline.stable_passing)
    ledger.event(
        "selfcheck",
        "execution_gate",
        task=bundle.task_id,
        ok=verdict.ok,
        fail_to_pass=len(verdict.fail_to_pass),
        pass_to_pass=len(verdict.pass_to_pass),
        problems=verdict.problems,
    )
    if not verdict.ok:
        raise RuntimeError(
            "seed fixture failed the execution gate:\n" + "\n".join(verdict.problems)
        )

    bundle.fail_to_pass = verdict.fail_to_pass
    bundle.pass_to_pass = verdict.pass_to_pass
    task_dir = write_task(bundle, CLICK, CACHE / "selfcheck")
    return task_dir, validate_task(task_dir, ledger=ledger)
