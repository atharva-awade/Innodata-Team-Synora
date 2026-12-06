"""Blind solver: can a real coding agent finish the task from the instruction alone?

Harbor's own gemini-cli agent runs each shipped task k times per model, exactly as
a judge would run any agent. Two things come out of it:

- a difficulty tier, from which models solve the task and how often;
- a clause heat map: for every clause, the share of attempts that failed at least
  one of its tests. A clause that every attempt misses while the rest pass points
  at an instruction that does not say enough, and is flagged for review.
"""

from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from synora.gates.traceability import clause_tags
from synora.harbor.images import build_environment_image, uses_local_twin
from synora.harbor.validate import _local_twin, harbor_run, relative, supports_egress_control
from synora.ledger import Ledger
from synora.paths import EVIDENCE
from synora.target import CLICK, Target

Tier = Literal["easy", "medium", "hard", "frontier", "unrated"]

# Gemini CLI release the solver installs in the task container. Later releases abort
# when the server asks for more than a 30 second wait, which a free-tier key's
# per-minute token limit does within the first minute of an attempt; this one waits
# out the server's own retry delay. SYNORA_GEMINI_CLI_VERSION overrides it.
GEMINI_CLI_VERSION = "0.45.3"

# An attempt whose agent died talking to the model API (overload, quota) says nothing
# about the task, so it is kept as evidence but not graded.
_API_FAILURE = re.compile(
    r"ApiError|RESOURCE_EXHAUSTED|UNAVAILABLE|high demand|Status: (429|5\d\d)", re.I
)


class Attempt(BaseModel):
    reward: float | None
    failing_features: list[str] = Field(default_factory=list)
    failing_regressions: int = 0
    failing_clauses: list[str] = Field(default_factory=list)
    crash: str = Field(default="", description="why the agent stopped before finishing")


class SolverRun(BaseModel):
    model: str
    attempts: list[Attempt]
    seconds: float
    jobs_dir: str

    @property
    def graded(self) -> list[Attempt]:
        return [a for a in self.attempts if a.reward is not None]

    @property
    def solved(self) -> int:
        return sum(a.reward == 1.0 for a in self.graded)

    @property
    def mean(self) -> float:
        values = [a.reward or 0.0 for a in self.graded]
        return round(sum(values) / len(values), 3) if values else 0.0


class Difficulty(BaseModel):
    task: str
    agent: str = "gemini-cli"
    runs: list[SolverRun]
    tier: Tier
    clause_failure: dict[str, float]
    review: list[str] = Field(
        default_factory=list, description="clauses every attempt missed while others passed"
    )


def clause_test_names(task_dir: Path) -> dict[str, list[str]]:
    """Clause id -> test function names, read from the shipped feature tests."""
    mapping: dict[str, list[str]] = {}
    for path in sorted((task_dir / "tests" / "feature").glob("test_*.py")):
        for name, ids in clause_tags(path.read_text(encoding="utf-8")).items():
            for clause in ids:
                mapping.setdefault(clause, []).append(name)
    return mapping


def read_attempts(jobs_dir: Path, clauses: dict[str, list[str]]) -> list[Attempt]:
    attempts = []
    for result in sorted(jobs_dir.rglob("result.json")):
        data = json.loads(result.read_text(encoding="utf-8"))
        if "verifier_result" not in data and "trial_name" not in data:
            continue
        reward = ((data.get("verifier_result") or {}).get("rewards") or {}).get("reward")
        crash = _api_failure(data.get("exception_info"))
        if crash:
            reward = None
        summary_path = result.parent / "verifier" / "summary.json"
        summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
        failing = summary.get("failing_features", [])
        names = {t.rsplit("::", 1)[-1].split("[", 1)[0] for t in failing}
        attempts.append(
            Attempt(
                reward=None if reward is None else float(reward),
                failing_features=failing,
                failing_regressions=len(summary.get("failing_regressions", [])),
                failing_clauses=sorted(c for c, tests in clauses.items() if names & set(tests)),
                crash=crash,
            )
        )
    return attempts


def _api_failure(exception: dict | None) -> str:
    if not exception:
        return ""
    text = f"{exception.get('exception_type', '')} {exception.get('exception_message', '')}"
    if not _API_FAILURE.search(text):
        return ""
    status = re.search(r"Status: (\d{3})|code: (\d{3})", text)
    code = next((g for g in status.groups() if g), "") if status else ""
    return f"model API failure{f' ({code})' if code else ''}: {exception.get('exception_type')}"


def tier_of(runs: list[SolverRun]) -> Tier:
    """Runs are ordered fast model first, strong model last. Only graded attempts count."""
    fast, strong = runs[0], runs[-1]
    if not any(run.graded for run in runs):
        return "unrated"
    if fast.graded and fast.solved == len(fast.graded):
        return "easy"
    if fast.solved or (strong.graded and strong.solved == len(strong.graded)):
        return "medium"
    if not strong.graded:
        return "unrated"  # the fast model failed and the strong one never finished
    if strong.solved or strong.mean >= 0.5:
        return "hard"
    return "frontier"


def clause_heat(runs: list[SolverRun], clauses: list[str]) -> tuple[dict[str, float], list[str]]:
    attempts = [a for run in runs for a in run.attempts if a.reward is not None]
    if not attempts:
        return {c: 0.0 for c in clauses}, []
    heat = {
        c: round(sum(c in a.failing_clauses for a in attempts) / len(attempts), 3) for c in clauses
    }
    others_pass = any(h < 1.0 for h in heat.values())
    review = [c for c, h in heat.items() if h == 1.0 and others_pass]
    return heat, review


def assess(
    task_dir: Path,
    models: list[str],
    attempts: int = 3,
    target: Target = CLICK,
    ledger: Ledger | None = None,
    concurrent: int = 1,
) -> Difficulty:
    """Grade a task by how often a blind agent solves it.

    Attempts run one at a time by default: a free-tier key allows about 15 requests
    and 250k input tokens a minute, which two agents in parallel overrun within a
    minute, and gemini-cli gives up on a rate limit after a few short retries.
    """
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("the blind solver needs GEMINI_API_KEY in the environment")
    task_dir = task_dir.resolve()
    run_dir = task_dir
    static_net = not supports_egress_control()
    if uses_local_twin() or static_net:
        twin_image = build_environment_image(target) if uses_local_twin() else None
        run_dir = _local_twin(task_dir, twin_image, static_verifier_network=static_net)
    clauses = clause_test_names(task_dir)
    out_root = EVIDENCE / "solver" / task_dir.name
    cli_version = os.environ.get("SYNORA_GEMINI_CLI_VERSION", GEMINI_CLI_VERSION)

    def run_model(model: str) -> SolverRun:
        jobs_dir = out_root / model.replace("/", "_")
        seconds = harbor_run(
            run_dir,
            "gemini-cli",
            attempts,
            jobs_dir,
            model=f"gemini/{model}",
            concurrent=concurrent,
            agent_kwargs={"version": cli_version} if cli_version else None,
        )
        return SolverRun(
            model=model,
            attempts=read_attempts(jobs_dir, clauses),
            seconds=seconds,
            jobs_dir=relative(jobs_dir),
        )

    # Each model has its own rate limits, so the models run side by side.
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        runs = list(pool.map(run_model, models))
    heat, review = clause_heat(runs, sorted(clauses, key=lambda c: int(c[1:])))
    result = Difficulty(
        task=task_dir.name,
        agent=f"gemini-cli {cli_version}" if cli_version else "gemini-cli",
        runs=runs,
        tier=tier_of(runs),
        clause_failure=heat,
        review=review,
    )
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "difficulty.json").write_text(result.model_dump_json(indent=1), encoding="utf-8")
    if ledger:
        ledger.event(
            "solver",
            "assessed",
            task=task_dir.name,
            tier=result.tier,
            solved={r.model: f"{r.solved}/{len(r.graded)}" for r in runs},
            crashed={r.model: len(r.attempts) - len(r.graded) for r in runs},
            review=review,
        )
    return result
