"""Evidence report: one JSON document with everything the pipeline proved.

The same document feeds the static report (report/index.html, readable without
running anything) and the live control room (`synora serve`).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from synora.baseline import BaselineReport, baseline_path
from synora.forge import CandidateResult, RunManifest, load_results
from synora.harbor.validate import ValidationResult
from synora.paths import EVIDENCE, ROOT, RUNS, TASKS
from synora.portfolio import Portfolio
from synora.target import CLICK, Target
from synora.text import strip_controls, tidy_python_examples

TEMPLATE = Path(__file__).resolve().parent / "ui" / "report.html"
PLACEHOLDER = "/*__SYNORA_DATA__*/null"
LEDGER_LIMIT = 4000
GATES = ["contract", "execution", "review", "strength", "order", "upstream"]


def _read(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _harbor(task_id: str, evidence: Path) -> dict | None:
    raw = _read(evidence / "harbor" / task_id / "validation.json")
    if raw is None:
        return None
    result = ValidationResult.model_validate(raw)
    return {
        "ok": result.ok,
        "lint_ok": result.lint_ok,
        "lint_findings": result.lint_findings,
        "runs": [run.model_dump() | {"ok": run.ok} for run in result.runs],
    }


def _reviews(run_dirs: list[Path], ledger: list[dict]) -> dict[str, dict]:
    """Last maintainer ruling per task: the in-loop gate, else the post-hoc review."""
    rulings: dict[str, dict] = {}
    for run_dir in run_dirs:
        for record in _read(run_dir / "reviews.json") or []:
            if record.get("review"):
                rulings[record["task"]] = record["review"] | {"source": "after the run"}
    for event in ledger:
        if event["stage"] == "review" and event["kind"] == "ruled" and event["task"]:
            if rulings.get(event["task"], {}).get("source") == "after the run":
                continue
            rulings[event["task"]] = {
                "flags": event["data"].get("flags", []),
                "realism": event["data"].get("realism"),
                "notes": event["data"].get("notes", ""),
                "source": "in the loop",
            }
    for ruling in rulings.values():
        if "flags" not in ruling:
            names = ("premise_true", "default_preserved", "design_sound")
            ruling["flags"] = [n for n in names if not ruling.get(n, True)]
    return rulings


def _task_view(
    result: CandidateResult,
    evidence: Path,
    selected: bool,
    review: dict | None = None,
    run_id: str = "",
) -> dict:
    bundle = result.bundle
    view = {
        "slug": result.slug,
        "run_id": run_id,
        "title": result.title,
        "axis": result.axis,
        "status": result.status,
        "reason": result.reason,
        "gate": result.gate,
        "selected": selected,
        "rounds": [r.model_dump() for r in result.rounds],
        "review": review,
    }
    if bundle is None:
        return view
    strength = result.strength
    view |= {
        "id": bundle.task_id,
        "instruction": tidy_python_examples(strip_controls(bundle.instruction)).rstrip() + "\n",
        "contract": bundle.contract.model_dump(),
        "patch": bundle.patch,
        "feature_tests": [t.model_dump() for t in bundle.feature_tests],
        "guard_tests": [t.model_dump() for t in bundle.guard_tests],
        "fail_to_pass": bundle.fail_to_pass,
        "pass_to_pass_count": len(bundle.pass_to_pass),
        "metrics": bundle.metrics,
        "trace": result.trace.model_dump() if result.trace else None,
        "strength": None
        if strength is None
        else {
            "coverage": strength.coverage.model_dump() | {"ratio": strength.coverage.ratio},
            "mutation_score": strength.mutation_score,
            "raw_mutation_score": strength.raw_mutation_score,
            "variants": [v.model_dump() for v in strength.variants],
            "error": strength.error,
        },
        "upstream": result.upstream.model_dump() if result.upstream else None,
        "harbor": _harbor(bundle.task_id, evidence) if selected else None,
        "difficulty": _read(evidence / "solver" / bundle.task_id / "difficulty.json"),
    }
    return view


def _funnel(
    ledger: list[dict],
    results: list[CandidateResult],
    chosen: list[str],
    reviews: dict[str, dict] | None = None,
) -> list[dict]:
    """Candidates still standing after each gate. A task accepted by a run without the
    in-loop review, but flagged by the review afterwards, stops at the review."""
    reviews = reviews or {}
    proposed = {e["task"] for e in ledger if e["stage"] == "ideate"}
    built = {r.slug for r in results}

    def stop(r: CandidateResult) -> str | None:
        if r.status == "accepted":
            return "review" if reviews.get(r.slug, {}).get("flags") else None
        return r.gate if r.gate in GATES else GATES[0]

    passed: dict[str, set[str]] = {}
    for gate_index, gate in enumerate(GATES):
        passed[gate] = {
            r.slug for r in results if stop(r) is None or GATES.index(stop(r)) > gate_index
        }
    rows = [
        {"stage": "proposed", "count": len(proposed | built)},
        {"stage": "built", "count": len(built)},
    ]
    labels = {
        "contract": "contract written",
        "execution": "fail-to-pass and traceability",
        "review": "maintainer review",
        "strength": "strength floor",
        "order": "order independent",
        "upstream": "absent upstream",
    }
    rows += [{"stage": labels[g], "count": len(passed[g])} for g in GATES]
    rows.append({"stage": "selected", "count": len(chosen)})
    return rows


def collect(
    run_ids: list[str] | None = None,
    *,
    runs: Path = RUNS,
    evidence: Path = EVIDENCE,
    target: Target = CLICK,
) -> dict:
    run_dirs = (
        [runs / r for r in run_ids]
        if run_ids
        else sorted(p.parent for p in runs.glob("*/manifest.json"))
    )
    manifests = [
        RunManifest.model_validate_json((d / "manifest.json").read_text(encoding="utf-8"))
        for d in run_dirs
    ]
    results = [r for d in run_dirs for r in load_results(d)]
    run_of = {r.slug: d.name for d in run_dirs for r in load_results(d)}
    ledger = [e for d in run_dirs for e in _ledger(d / "ledger.jsonl")]
    ledger.sort(key=lambda e: e["ts"])
    portfolio_raw = _read(evidence / "portfolio.json")
    portfolio = Portfolio.model_validate(portfolio_raw) if portfolio_raw else None
    chosen = portfolio.chosen if portfolio else []
    summaries = [_read(d / "summary.json") or {} for d in run_dirs]

    baseline_raw = _read(baseline_path(target))
    baseline = None
    if baseline_raw:
        report = BaselineReport.model_validate(baseline_raw)
        baseline = {
            "runs": [r.model_dump() for r in report.runs],
            "stable": len(report.stable_passing),
            "flaky": len(report.flaky),
            "never": len(report.never_passing),
            "never_passing": report.never_passing,
        }

    usage: dict[str, int] = {}
    for summary in summaries:
        for key, value in (summary.get("usage") or {}).items():
            if isinstance(value, int):
                usage[key] = usage.get(key, 0) + value

    by_slug = {r.slug: r for r in results}
    reviews = _reviews(run_dirs, ledger)
    tasks = [
        _task_view(by_slug[s], evidence, True, reviews.get(s), run_of[s])
        for s in chosen
        if s in by_slug
    ]
    others = [
        _task_view(r, evidence, False, reviews.get(r.slug), run_of[r.slug])
        for r in results
        if r.slug not in chosen
    ]

    return {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "target": {
            "name": target.name,
            "url": target.url,
            "tag": target.tag,
            "commit": target.commit,
            "license": target.license,
        },
        "runs": [m.model_dump() for m in manifests],
        "baseline": baseline,
        "usage": usage,
        "funnel": _funnel(ledger, results, chosen, reviews),
        "tasks": tasks,
        "candidates": others,
        "portfolio": portfolio.model_dump() if portfolio else None,
        "ledger": ledger[-LEDGER_LIMIT:],
        "shipped": sorted(p.name for p in TASKS.glob("*/task.toml")) if TASKS.exists() else [],
    }


def _ledger(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def render(data: dict, template: Path = TEMPLATE) -> str:
    html = template.read_text(encoding="utf-8")
    if PLACEHOLDER not in html:
        raise RuntimeError(f"{template} has no data placeholder; rebuild the UI")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return html.replace(PLACEHOLDER, payload, 1)


def write_report(data: dict, out: Path = ROOT / "report") -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), "utf-8")
    page = out / "index.html"
    page.write_text(render(data), encoding="utf-8")
    return page
