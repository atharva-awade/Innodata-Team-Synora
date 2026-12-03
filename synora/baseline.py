"""Stage 1: lock the baseline.

Builds the exact image every task uses, runs the full upstream suite several
times (in file order, then shuffled) with networking off, and records which
tests pass every time. Only those become pass_to_pass candidates.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from pydantic import BaseModel

from synora import docker
from synora.harbor.images import build_environment_image
from synora.ledger import Ledger
from synora.paths import ASSETS, CACHE, EVIDENCE
from synora.target import Target

_RUNNER = """
import sys
from pathlib import Path
sys.path.insert(0, "/synora")
import grade
seed = None if sys.argv[1] == "none" else int(sys.argv[1])
name = sys.argv[2]
out = Path("/out")
grade.run_suite(Path("/app"), Path("/synora"), out / f"{name}.json", out / f"{name}.log", seed)
"""

SEEDS: tuple[int | None, ...] = (None, 1013, 2027)


class SuiteRun(BaseModel):
    name: str
    seed: int | None
    passed: int
    failed: int
    skipped: int
    other: int
    seconds: float


class BaselineReport(BaseModel):
    target: str
    tag: str
    commit: str
    image: str
    image_id: str
    runs: list[SuiteRun]
    stable_passing: list[str]
    flaky: list[str]
    never_passing: list[str]


def run_suite_in_image(tag: str, out: Path, name: str, seed: int | None) -> tuple[dict, float]:
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    result = docker.run(
        tag,
        ["python", "-c", _RUNNER, "none" if seed is None else str(seed), name],
        mounts=(docker.Mount(ASSETS, "/synora"), docker.Mount(out, "/out", read_only=False)),
        user="root",
        workdir="/app",
    )
    seconds = time.monotonic() - started
    report_path = out / f"{name}.json"
    if not report_path.exists():
        raise docker.DockerError(f"suite run {name} produced no report:\n{result.stderr[-3000:]}")
    return json.loads(report_path.read_text(encoding="utf-8")), seconds


def lock_baseline(target: Target, ledger: Ledger | None = None) -> BaselineReport:
    tag = build_environment_image(target)
    out = CACHE / "baseline" / target.slug
    runs: list[SuiteRun] = []
    outcome_sets: list[dict[str, str]] = []

    for index, seed in enumerate(SEEDS):
        name = f"run-{index}"
        report, seconds = run_suite_in_image(tag, out, name, seed)
        outcomes = report["outcomes"]
        outcome_sets.append(outcomes)
        values = list(outcomes.values())
        run = SuiteRun(
            name=name,
            seed=seed,
            passed=values.count("passed"),
            failed=values.count("failed") + values.count("error"),
            skipped=values.count("skipped"),
            other=sum(v not in {"passed", "failed", "error", "skipped"} for v in values),
            seconds=round(seconds, 2),
        )
        runs.append(run)
        if ledger:
            ledger.event("baseline", "suite_run", **run.model_dump())

    all_ids = set().union(*outcome_sets)
    stable = sorted(t for t in all_ids if all(o.get(t) == "passed" for o in outcome_sets))
    never = sorted(t for t in all_ids if all(o.get(t) != "passed" for o in outcome_sets))
    flaky = sorted(all_ids - set(stable) - set(never))

    report = BaselineReport(
        target=target.name,
        tag=target.tag,
        commit=target.commit,
        image=tag,
        image_id=docker.image_id(tag),
        runs=runs,
        stable_passing=stable,
        flaky=flaky,
        never_passing=never,
    )
    destination = baseline_path(target)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(report.model_dump_json(indent=1), encoding="utf-8")
    if ledger:
        ledger.event(
            "baseline",
            "locked",
            stable=len(stable),
            flaky=len(flaky),
            never_passing=len(never),
            image_id=report.image_id,
        )
    return report


def baseline_path(target: Target) -> Path:
    return EVIDENCE / "baseline" / f"{target.slug}-{target.short_commit}.json"


def load_baseline(target: Target) -> BaselineReport:
    return BaselineReport.model_validate_json(baseline_path(target).read_text(encoding="utf-8"))
