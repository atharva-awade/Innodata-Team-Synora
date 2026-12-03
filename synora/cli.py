"""Command line entry point: `synora <command>`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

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


@app.command(name="map")
def map_repo(coverage: bool = True) -> None:
    """Map symbols, extension seams and per-test coverage at the base commit."""
    from synora.cartography import map_repository

    carto = map_repository(CLICK, with_coverage=coverage)
    console.print(
        f"{len(carto.modules)} modules, {len(carto.symbols)} symbols, "
        f"{len(carto.seams)} seams, {carto.covered_tests} test contexts"
    )
    for seam in carto.seams:
        console.print(f"  [{seam.kind}] {seam.name}: {seam.detail[:90]}")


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


@app.command()
def forge(
    run_id: Annotated[str, typer.Option(help="Folder name under runs/ for this run.")],
    replay: Annotated[
        bool, typer.Option(help="Answer every model call from the cassette.")
    ] = False,
    axis: Annotated[
        list[str] | None, typer.Option(help="Axes to cover (default: all). New runs only.")
    ] = None,
    per_axis: Annotated[int, typer.Option(help="Candidates to build per axis. New runs only.")] = 1,
    ambition: Annotated[
        str,
        typer.Option(help="standard, or hard for cross-module features. New runs only."),
    ] = "standard",
    workers: Annotated[int, typer.Option(help="Candidates built in parallel.")] = 3,
    harbor: Annotated[bool, typer.Option(help="Lint and run nop/oracle on accepted tasks.")] = True,
) -> None:
    """Generate feature tasks: ideate, author, gate, repair, package and validate."""
    from synora.forge import Factory
    from synora.harbor.packager import write_task
    from synora.harbor.validate import validate_task

    if ambition not in ("standard", "hard"):
        raise typer.BadParameter("ambition is standard or hard")
    factory = Factory(
        run_id,
        "replay" if replay else "live",
        axes=axis or None,
        per_axis=per_axis,
        ambition=ambition,
    )
    console.print(f"models: {factory.manifest.models}")
    console.print(f"upstream main: {factory.manifest.upstream_commit[:12]}")
    console.print(f"axes: {len(factory.manifest.axes)} x {factory.manifest.per_axis}")
    bar = factory.manifest.bar
    console.print(
        f"bar: mutants {bar.mutation_floor:.0%}, coverage {bar.coverage_floor:.0%}, "
        f"decoys {bar.decoy_floor:.0%}, {bar.min_patch_lines}+ lines; "
        f"ambition {factory.manifest.ambition}"
    )
    results = factory.run(workers=workers)

    table = Table(title=f"run {run_id}")
    for column in ("axis", "task", "status", "rounds", "F2P", "harbor"):
        table.add_column(column)
    staged = factory.run_dir / "tasks"
    for result in results:
        verdict = ""
        if result.status == "accepted" and result.bundle is not None:
            task_dir = write_task(result.bundle, CLICK, staged)
            if harbor:
                check = validate_task(task_dir, ledger=factory.ledger)
                verdict = "ok" if check.ok else "failed"
        table.add_row(
            result.axis,
            result.slug,
            result.status if result.status == "accepted" else f"rejected: {result.reason[:60]}",
            str(len(result.rounds)),
            str(len(result.bundle.fail_to_pass)) if result.bundle else "",
            verdict,
        )
    console.print(table)
    usage = factory.client.usage
    console.print(
        f"model calls: {usage.calls} live, {usage.cached} from cassette; "
        f"tokens in {usage.input_tokens}, out {usage.output_tokens}, "
        f"thinking {usage.thinking_tokens}"
    )


@app.command()
def review(
    run_id: Annotated[list[str], typer.Option(help="Runs to review (repeatable).")],
    replay: Annotated[bool, typer.Option(help="Answer from the run's cassette.")] = False,
) -> None:
    """Maintainer review of every accepted task: premise, default behaviour, design."""
    from synora.paths import RUNS
    from synora.review import load_reviews, review_run

    table = Table(title="maintainer review")
    for column in ("run", "task", "realism", "flags", "notes"):
        table.add_column(column)
    for run in run_id:
        review_run(run, "replay" if replay else "live")
        for slug, record in load_reviews(RUNS / run).items():
            if record.review is None:
                table.add_row(run, slug, "", "error", record.error[:80])
                continue
            r = record.review
            table.add_row(run, slug, str(r.realism), ", ".join(r.flags), r.notes[:120])
    console.print(table)


@app.command()
def select(
    run_id: Annotated[list[str], typer.Option(help="Runs to choose from (repeatable).")],
    count: Annotated[int, typer.Option(help="How many tasks to ship.")] = 5,
    harbor: Annotated[bool, typer.Option(help="Re-run lint, nop and oracle on the picks.")] = True,
) -> None:
    """Pick the most varied strong tasks across runs and publish them to tasks/."""
    import json
    import shutil

    from synora.cartography import load_cartography
    from synora.forge import RunManifest, bar_misses, load_results, strictest
    from synora.harbor.validate import validate_task
    from synora.paths import RUNS
    from synora.portfolio import select as choose
    from synora.review import load_reviews

    results = [r for run in run_id for r in load_results(RUNS / run)]
    source_of = {r.slug: RUNS / run for run in run_id for r in load_results(RUNS / run)}
    reviews = {k: v for run in run_id for k, v in load_reviews(RUNS / run).items()}
    flags = {k: v.review.flags for k, v in reviews.items() if v.review}
    manifests = [
        RunManifest.model_validate_json((RUNS / run / "manifest.json").read_text(encoding="utf-8"))
        for run in run_id
    ]
    bar = strictest([m.bar for m in manifests])
    below = {r.slug: bar_misses(r, bar) for r in results if r.status == "accepted"}
    portfolio = choose(results, load_cartography(CLICK), count=count, flags=flags, below_bar=below)
    evidence = EVIDENCE / "tasks"
    shipped = {next(r for r in results if r.slug == s).bundle.task_id for s in portfolio.chosen}
    candidates = {r.bundle.task_id for r in results if r.bundle is not None}
    harbor_runs = [EVIDENCE / "harbor" / t for t in sorted(candidates - shipped)]
    for folder in [*TASKS.glob("*"), *evidence.glob("*"), *harbor_runs]:
        if folder.is_dir() and folder.name not in shipped:
            shutil.rmtree(folder)  # a task the new portfolio no longer ships
    for slug in portfolio.chosen:
        result = next(r for r in results if r.slug == slug)
        task_id = result.bundle.task_id
        staged = source_of[slug] / "tasks" / task_id
        target = TASKS / task_id
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(staged, target)
        folder = evidence / task_id
        folder.mkdir(parents=True, exist_ok=True)
        record = result.model_dump(exclude={"bundle"})
        record["metrics"] = result.bundle.metrics
        if slug in reviews:
            record["review"] = reviews[slug].model_dump()
        (folder / "gates.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    (EVIDENCE / "portfolio.json").write_text(portfolio.model_dump_json(indent=1), encoding="utf-8")

    table = Table(title=f"portfolio (min pairwise distance {portfolio.min_distance:.2f})")
    for column in ("task", "axis", "quality", "nearest", "distance", "harbor"):
        table.add_column(column)
    for step in portfolio.order:
        result = next(r for r in results if r.slug == step["task"])
        verdict = ""
        if harbor:
            check = validate_task(TASKS / result.bundle.task_id, ledger=_ledger())
            verdict = "ok" if check.ok else "failed"
        distance = step["distance_to_nearest"]
        table.add_row(
            step["task"],
            result.axis,
            f"{step['quality']:.2f}",
            step["nearest"] or "",
            "" if distance is None else f"{distance:.2f}",
            verdict,
        )
    console.print(table)


def _manifest_models() -> list[str]:
    """Fast and strong models from the most recent factory run."""
    import json

    from synora.paths import RUNS

    manifests = sorted(RUNS.glob("*/manifest.json"), key=lambda p: p.stat().st_mtime)
    if not manifests:
        raise typer.BadParameter("no factory run yet; pass --model fast --model strong")
    models = json.loads(manifests[-1].read_text(encoding="utf-8"))["models"]
    return list(dict.fromkeys([models["fast"], models["strong"]]))


@app.command()
def solve(
    task: Annotated[
        list[Path] | None, typer.Option(help="Task folders (default: all in tasks/).")
    ] = None,
    model: Annotated[list[str] | None, typer.Option(help="Gemini models, fast first.")] = None,
    attempts: Annotated[int, typer.Option(help="Attempts per model.")] = 3,
    concurrent: Annotated[
        int, typer.Option(help="Attempts run at once (1 keeps a free-tier key under its limits).")
    ] = 1,
) -> None:
    """Run Harbor's gemini-cli agent blind on shipped tasks and grade their difficulty."""

    from synora.solver import assess

    models = model or _manifest_models()
    folders = task or sorted(p for p in TASKS.iterdir() if (p / "task.toml").exists())
    table = Table(title="blind solver")
    for column in ("task", *models, "tier", "review"):
        table.add_column(column)
    for folder in folders:
        result = assess(folder, models, attempts=attempts, ledger=_ledger(), concurrent=concurrent)
        cells = [
            f"{r.solved}/{len(r.graded)} (mean {r.mean:.2f})"
            + (
                f", {len(r.attempts) - len(r.graded)} crashed"
                if len(r.graded) < len(r.attempts)
                else ""
            )
            for r in result.runs
        ]
        table.add_row(folder.name, *cells, result.tier, ", ".join(result.review))
    console.print(table)


@app.command()
def report(
    run_id: Annotated[
        list[str] | None, typer.Option(help="Runs to include (default: all).")
    ] = None,
) -> None:
    """Write report/index.html: every gate result in one self-contained page."""
    from synora.report import collect, write_report

    page = write_report(collect(run_id or None))
    console.print(f"wrote {page}")


@app.command()
def serve(
    port: Annotated[int, typer.Option(help="Port to listen on.")] = 8765,
    host: Annotated[str, typer.Option(help="Interface to bind.")] = "127.0.0.1",
    run_id: Annotated[list[str] | None, typer.Option(help="Runs to follow (default: all).")] = None,
) -> None:
    """Serve the live control room; it follows the ledger while a run is going."""
    from synora.serve import serve as start

    server = start(host, port, run_id or None)
    console.print(f"control room on http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    app()
