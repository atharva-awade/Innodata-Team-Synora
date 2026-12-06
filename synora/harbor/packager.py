"""Write a TaskBundle to disk as a Harbor 0.25 task package."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import tomli_w
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from synora import __version__
from synora.models import TaskBundle
from synora.paths import ASSETS, TEMPLATES
from synora.target import Target
from synora.text import strip_controls, tidy_python_examples

_jinja = Environment(
    loader=FileSystemLoader(TEMPLATES),
    undefined=StrictUndefined,
    keep_trailing_newline=True,
    autoescape=False,
)


def render_dockerfile(target: Target) -> str:
    return _jinja.get_template("Dockerfile.j2").render(target=target)


def task_config(bundle: TaskBundle, target: Target) -> dict:
    contract = bundle.contract
    metadata = {
        "repo": target.name,
        "repo_url": target.url,
        "base_tag": target.tag,
        "base_commit": target.commit,
        "license": target.license,
        "category": "software_engineering",
        "task_type": "feature",
        "behaviour_axis": contract.axis,
        "clauses": len(contract.clauses),
        "feature_tests": len(bundle.fail_to_pass),
        "regression_tests": len(bundle.pass_to_pass),
        "generator": f"taskwright {__version__}",
    }
    metadata.update(bundle.metrics)
    return {
        "schema_version": "1.4",
        "artifacts": [f"/app/{target.source_dir}"],
        "task": {
            "name": f"taskwright/{bundle.task_id}",
            "version": "1.0.0",
            "description": contract.title,
            "authors": [{"name": "Team Synora"}],
            "keywords": ["click", "python", "feature", contract.axis],
        },
        "metadata": metadata,
        "verifier": {
            "timeout_sec": 900.0,
            "environment_mode": "separate",
            "network_mode": "no-network",
        },
        "agent": {"timeout_sec": 1800.0, "user": "agent"},
        "environment": {
            "network_mode": "public",
            "build_timeout_sec": 900.0,
            "cpus": 2,
            "memory_mb": 4096,
        },
    }


def _write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    if executable:
        path.chmod(0o755)


def write_task(bundle: TaskBundle, target: Target, tasks_dir: Path) -> Path:
    if not bundle.fail_to_pass:
        raise ValueError("a task needs at least one fail_to_pass test")
    root = tasks_dir / bundle.task_id
    if root.exists():
        shutil.rmtree(root)

    instruction = tidy_python_examples(strip_controls(bundle.instruction))
    _write(root / "instruction.md", instruction.rstrip() + "\n")
    _write(root / "task.toml", tomli_w.dumps(task_config(bundle, target)))
    _write(root / "environment" / "Dockerfile", render_dockerfile(target))

    patch = bundle.patch if bundle.patch.endswith("\n") else bundle.patch + "\n"
    _write(root / "solution" / "feature.patch", patch)
    _write(root / "solution" / "solve.sh", (ASSETS / "solve.sh").read_text(), executable=True)

    tests = root / "tests"
    _write(tests / "test.sh", (ASSETS / "test.sh").read_text(), executable=True)
    _write(tests / "grade.py", (ASSETS / "grade.py").read_text())
    _write(tests / "synora_report.py", (ASSETS / "synora_report.py").read_text())
    for test in bundle.feature_tests:
        _write(tests / "feature" / test.name, test.content)
    for test in bundle.guard_tests:
        _write(tests / "guard" / test.name, test.content)
    _write(tests / "fail_to_pass.json", json.dumps(bundle.fail_to_pass, indent=1) + "\n")
    _write(tests / "pass_to_pass.json", json.dumps(bundle.pass_to_pass, indent=1) + "\n")
    _write(root / "contract.json", bundle.contract.model_dump_json(indent=2) + "\n")
    return root
