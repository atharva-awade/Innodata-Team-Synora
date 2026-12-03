"""Run the official validation matrix on a task package with Harbor.

harbor lint --select ALL <task>
harbor run -p <task> -a nop    -k 1 -o <out> --no-delete -y   -> reward 0.0
harbor run -p <task> -a oracle -k 1 -o <out> --no-delete -y   -> reward 1.0
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import tomli_w
from pydantic import BaseModel

from synora.harbor.images import build_environment_image, uses_local_twin
from synora.ledger import Ledger
from synora.paths import CACHE, EVIDENCE, ROOT
from synora.target import CLICK, Target

EXPECTED = {"nop": 0.0, "oracle": 1.0}


class AgentRun(BaseModel):
    agent: str
    attempts: int
    rewards: list[float | None]
    expected: float
    seconds: float
    jobs_dir: str

    @property
    def ok(self) -> bool:
        return len(self.rewards) == self.attempts and all(r == self.expected for r in self.rewards)


class ValidationResult(BaseModel):
    task: str
    lint_ok: bool
    lint_findings: list[dict]
    runs: list[AgentRun]
    local_twin_image: str | None = None

    @property
    def ok(self) -> bool:
        return self.lint_ok and all(run.ok for run in self.runs)


def _harbor() -> str:
    candidate = Path(sys.executable).with_name("harbor")
    return str(candidate) if candidate.exists() else "harbor"


def lint(task_dir: Path) -> tuple[bool, list[dict]]:
    proc = subprocess.run(
        [_harbor(), "lint", "--select", "ALL", "--json", str(task_dir)],
        capture_output=True,
        text=True,
    )
    try:
        findings = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        findings = [{"message": (proc.stdout + proc.stderr)[-2000:]}]
    return proc.returncode == 0 and not findings, findings


def _local_twin(task_dir: Path, image: str) -> Path:
    """Copy of the task that tells Harbor to use the locally built twin image."""
    twin = CACHE / "twins" / task_dir.name
    if twin.exists():
        shutil.rmtree(twin)
    shutil.copytree(task_dir, twin)
    import tomllib

    config = tomllib.loads((twin / "task.toml").read_text(encoding="utf-8"))
    config.setdefault("environment", {})["docker_image"] = image
    (twin / "task.toml").write_text(tomli_w.dumps(config), encoding="utf-8")
    return twin


def _rewards(jobs_dir: Path) -> list[float | None]:
    rewards: list[float | None] = []
    for result in sorted(jobs_dir.rglob("result.json")):
        data = json.loads(result.read_text(encoding="utf-8"))
        if "verifier_result" not in data and "trial_name" not in data:
            continue
        verifier = data.get("verifier_result") or {}
        value = (verifier.get("rewards") or {}).get("reward")
        rewards.append(None if value is None else float(value))
    return rewards


def harbor_run(
    task_dir: Path,
    agent: str,
    attempts: int,
    jobs_dir: Path,
    *,
    model: str | None = None,
    timeout: int | None = None,
    concurrent: int | None = None,
    agent_kwargs: dict[str, str] | None = None,
) -> float:
    """Run one Harbor job into a fresh `jobs_dir`; return wall-clock seconds."""
    if jobs_dir.exists():
        shutil.rmtree(jobs_dir)
    jobs_dir.mkdir(parents=True)
    command = [_harbor(), "run", "-p", str(task_dir), "-a", agent, "-k", str(attempts)]
    if model:
        command += ["-m", model]
    if concurrent:
        command += ["-n", str(concurrent)]
    for key, value in (agent_kwargs or {}).items():
        command += ["--ak", f"{key}={value}"]
    command += ["-o", str(jobs_dir), "--no-delete", "-y", "-q"]
    started = time.monotonic()
    subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    seconds = round(time.monotonic() - started, 1)
    scrub_paths(jobs_dir)
    return seconds


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name


def run_agent(task_dir: Path, agent: str, attempts: int, out_root: Path) -> AgentRun:
    jobs_dir = out_root / agent
    seconds = harbor_run(task_dir, agent, attempts, jobs_dir)
    return AgentRun(
        agent=agent,
        attempts=attempts,
        rewards=_rewards(jobs_dir),
        expected=EXPECTED[agent],
        seconds=seconds,
        jobs_dir=relative(jobs_dir),
    )


_TEXT_SUFFIXES = {".json", ".log", ".txt", ".jsonl"}


def scrub_paths(folder: Path) -> None:
    """Replace machine-specific absolute paths in Harbor job logs with stable names."""
    replacements = [(str(Path(sys.prefix).resolve()), "<venv>"), (str(ROOT), "<repo>")]
    for path in folder.rglob("*"):
        if not path.is_file() or path.suffix not in _TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        cleaned = text
        for old, new in replacements:
            cleaned = cleaned.replace(old, new)
        if cleaned != text:
            path.write_text(cleaned, encoding="utf-8")


def validate_task(
    task_dir: Path,
    *,
    attempts: int = 1,
    target: Target = CLICK,
    ledger: Ledger | None = None,
) -> ValidationResult:
    task_dir = task_dir.resolve()
    lint_ok, findings = lint(task_dir)

    run_dir = task_dir
    twin_image = None
    if uses_local_twin():
        twin_image = build_environment_image(target)
        run_dir = _local_twin(task_dir, twin_image)

    out_root = EVIDENCE / "harbor" / task_dir.name
    runs = [run_agent(run_dir, agent, attempts, out_root) for agent in ("nop", "oracle")]
    result = ValidationResult(
        task=task_dir.name,
        lint_ok=lint_ok,
        lint_findings=findings,
        runs=runs,
        local_twin_image=twin_image,
    )
    (out_root / "validation.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    if ledger:
        ledger.event(
            "harbor",
            "validated",
            task=task_dir.name,
            ok=result.ok,
            lint_ok=lint_ok,
            rewards={run.agent: run.rewards for run in runs},
        )
    return result
