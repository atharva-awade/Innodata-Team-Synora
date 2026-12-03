"""Command line entry point: `synora <command>`."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from synora.paths import EVIDENCE, TASKS
from synora.target import CLICK

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


def _ledger():
    from synora.ledger import Ledger

    return Ledger(EVIDENCE / "ledger.jsonl")


@app.command()
def baseline() -> None:
    """Build the base image and lock the passing test set at the base commit."""
    from synora.baseline import lock_baseline

    report = lock_baseline(CLICK, _ledger())
    table = Table(title=f"{report.target} @ {report.tag} ({report.commit[:12]})")
    for column in ("run", "seed", "passed", "failed", "skipped", "other", "seconds"):
        table.add_column(column, justify="right")
    for run in report.runs:
        table.add_row(
            run.name,
            str(run.seed),
            str(run.passed),
            str(run.failed),
            str(run.skipped),
            str(run.other),
            f"{run.seconds:.1f}",
        )
    console.print(table)
    console.print(
        f"stable passing: {len(report.stable_passing)}  flaky: {len(report.flaky)}  "
        f"never passing: {len(report.never_passing)}"
    )


@app.command()
def package(bundle: Path, out: Path = TASKS) -> None:
    """Write a task bundle (JSON) as a Harbor task package."""
    from synora.harbor.packager import write_task
    from synora.models import TaskBundle

    task = TaskBundle.model_validate_json(bundle.read_text(encoding="utf-8"))
    path = write_task(task, CLICK, out)
    console.print(f"wrote {path}")


@app.command()
def validate(task_dir: Path, attempts: int = 1) -> None:
    """Run harbor lint, then the nop and oracle agents, on one task package."""
    from synora.harbor.validate import validate_task

    result = validate_task(task_dir, attempts=attempts, ledger=_ledger())
    console.print_json(result.model_dump_json())
    raise typer.Exit(code=0 if result.ok else 1)


@app.command()
def selfcheck() -> None:
    """Prove the gate, packager and Harbor path end to end on a fixed fixture."""
    from synora.selfcheck import run_selfcheck

    task_dir, result = run_selfcheck(_ledger())
    console.print(f"package: {task_dir}")
    console.print(f"lint clean: {result.lint_ok}")
    for run in result.runs:
        console.print(
            f"{run.agent}: rewards {run.rewards} (expected {run.expected}) in {run.seconds}s"
        )
    if result.lint_findings:
        console.print_json(data=result.lint_findings)
    raise typer.Exit(code=0 if result.ok else 1)


if __name__ == "__main__":
    app()
