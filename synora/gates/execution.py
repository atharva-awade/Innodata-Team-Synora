"""Execution gate: run the suite at the base commit and with the reference patch.

A candidate passes only when
  - every feature test fails at base and passes with the patch,
  - every guard test passes both at base and with the patch,
  - every test in the locked baseline still passes with the patch.

A guard test that already fails at base is a wrong guess about existing behaviour,
not a defect of the task: it is reported in `wrong_guards` and dropped from the
package instead of costing a repair round.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from synora import docker
from synora.models import TaskBundle, TestFile
from synora.paths import ASSETS

_RUNNER = """
import sys
from pathlib import Path
sys.path.insert(0, "/synora")
import grade
grade.install_task_tests(Path("/app"), Path("/stage"))
seed = None if sys.argv[1] == "none" else int(sys.argv[1])
grade.run_suite(Path("/app"), Path("/synora"), Path("/out/" + sys.argv[2] + ".json"),
                Path("/out/" + sys.argv[2] + ".log"), seed)
"""


class SuiteOutcome(BaseModel):
    label: str
    applied_patch: bool
    seed: int | None
    outcomes: dict[str, str]
    collection_errors: dict[str, str] = Field(default_factory=dict)
    log: str = ""


class ExecutionVerdict(BaseModel):
    ok: bool
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    problems: list[str]
    feature_ids: list[str]
    guard_ids: list[str]
    wrong_guards: list[str] = Field(
        default_factory=list, description="guard tests that fail on the unmodified library"
    )


def node_ids(files: list[TestFile], outcomes: dict[str, str]) -> list[str]:
    """Outcome ids that belong to `files`, limited to names the files still define."""
    ids: list[str] = []
    for test in files:
        prefix = f"tests/{test.name}::"
        defined = _top_level_names(test.content)
        ids += [
            t
            for t in outcomes
            if t.startswith(prefix)
            and (defined is None or t[len(prefix) :].split("::")[0].split("[")[0] in defined)
        ]
    return sorted(ids)


def _top_level_names(source: str) -> set[str] | None:
    import ast

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return {node.name for node in tree.body if isinstance(node, kinds)}


def run_once(
    image: str,
    bundle: TaskBundle,
    *,
    apply_patch: bool,
    label: str,
    seed: int | None = None,
    patch_text: str | None = None,
) -> SuiteOutcome:
    with tempfile.TemporaryDirectory(prefix="synora-stage-") as tmp:
        stage = Path(tmp) / "stage"
        out = Path(tmp) / "out"
        for group, files in (("feature", bundle.feature_tests), ("guard", bundle.guard_tests)):
            (stage / group).mkdir(parents=True, exist_ok=True)
            for test in files:
                (stage / group / test.name).write_text(test.content, encoding="utf-8", newline="\n")
        (stage / "feature.patch").write_text(
            patch_text or bundle.patch, encoding="utf-8", newline="\n"
        )
        out.mkdir()
        out.chmod(0o777)

        steps = []
        if apply_patch:
            steps.append(
                "git -c safe.directory=/app apply --whitespace=nowarn /stage/feature.patch"
            )
        steps.append(f"python -c '{_RUNNER}' {'none' if seed is None else seed} {label}")
        result = docker.run(
            image,
            ["bash", "-c", " && ".join(steps)],
            mounts=(
                docker.Mount(ASSETS, "/synora"),
                docker.Mount(stage, "/stage"),
                docker.Mount(out, "/out", read_only=False),
            ),
            user="root",
            workdir="/app",
        )
        report_path = out / f"{label}.json"
        if not report_path.exists():
            return SuiteOutcome(
                label=label,
                applied_patch=apply_patch,
                seed=seed,
                outcomes={},
                collection_errors={"<run>": (result.stdout + result.stderr)[-3000:]},
            )
        report = json.loads(report_path.read_text(encoding="utf-8"))
        log = (out / f"{label}.log").read_text(encoding="utf-8")
        return SuiteOutcome(
            label=label,
            applied_patch=apply_patch,
            seed=seed,
            outcomes=report["outcomes"],
            collection_errors=report.get("collection_errors", {}),
            log=log,
        )


def judge(
    bundle: TaskBundle,
    base: SuiteOutcome,
    patched: SuiteOutcome,
    stable_passing: list[str],
) -> ExecutionVerdict:
    problems: list[str] = []
    if "<run>" in patched.collection_errors:
        problems.append("patch did not apply or the suite did not run")

    feature_ids = node_ids(bundle.feature_tests, patched.outcomes)
    guard_ids = node_ids(bundle.guard_tests, patched.outcomes)
    if not feature_ids:
        problems.append("no feature tests were collected with the patch applied")

    fail_to_pass = []
    for test_id in feature_ids:
        before, after = base.outcomes.get(test_id, "missing"), patched.outcomes[test_id]
        if after != "passed":
            problems.append(f"feature test does not pass with the patch: {test_id} ({after})")
        elif before == "passed":
            problems.append(f"feature test already passes at base: {test_id}")
        else:
            fail_to_pass.append(test_id)

    wrong_guards = [t for t in guard_ids if base.outcomes.get(t) != "passed"]
    for test_id in guard_ids:
        if test_id not in wrong_guards and patched.outcomes.get(test_id) != "passed":
            problems.append(f"guard test breaks with the patch: {test_id}")
    guard_ids = [t for t in guard_ids if t not in wrong_guards]

    regressions = [t for t in stable_passing if patched.outcomes.get(t) != "passed"]
    problems.extend(f"regression with the patch: {t}" for t in regressions[:20])
    if len(regressions) > 20:
        problems.append(f"... and {len(regressions) - 20} more regressions")

    pass_to_pass = sorted(set(stable_passing) | set(guard_ids))
    return ExecutionVerdict(
        ok=not problems,
        fail_to_pass=fail_to_pass,
        pass_to_pass=pass_to_pass,
        problems=problems,
        feature_ids=feature_ids,
        guard_ids=guard_ids,
        wrong_guards=wrong_guards,
    )


def prune_tests(source: str, names: set[str]) -> str:
    """Remove the named top-level test functions (with their decorators) from a module.

    Returns "" when no test function is left, so an empty guard module is not shipped.
    """
    import ast

    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    drop: set[int] = set()
    kept = 0
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        if node.name in names:
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
            drop.update(range(start - 1, node.end_lineno or node.lineno))
        elif node.name.startswith("test"):
            kept += 1
    if not kept:
        return ""
    text = "".join(line for i, line in enumerate(lines) if i not in drop)
    while "\n\n\n\n" in text:
        text = text.replace("\n\n\n\n", "\n\n\n")
    return text
