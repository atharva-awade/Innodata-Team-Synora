"""Grade a task inside the verifier container.

Reward rules from the Innodata Track 1 guide:
  - any pass_to_pass test that does not pass  -> 0.0
  - otherwise                                 -> share of fail_to_pass tests that pass

The verifier container starts from the pristine task image. Only the agent's
source tree is copied in, so the existing tests and their configuration are
the ones from the base commit, whatever the agent did to its own copy.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(os.environ.get("SYNORA_REPO", "/app"))
TESTS = Path(os.environ.get("SYNORA_TESTS", "/tests"))
OUT = Path(os.environ.get("SYNORA_OUT", "/logs/verifier"))
TIMEOUT_SEC = 900


def score(outcomes: dict[str, str], fail_to_pass: list[str], pass_to_pass: list[str]) -> dict:
    def passed(test_id: str) -> bool:
        return outcomes.get(test_id) == "passed"

    regressions = [t for t in pass_to_pass if not passed(t)]
    feature_passed = [t for t in fail_to_pass if passed(t)]
    if regressions:
        reward = 0.0
    elif fail_to_pass:
        reward = len(feature_passed) / len(fail_to_pass)
    else:
        reward = 0.0
    return {
        "reward": round(reward, 6),
        "feature_passed": len(feature_passed),
        "feature_total": len(fail_to_pass),
        "regressions_failed": len(regressions),
        "regressions_total": len(pass_to_pass),
        "failing_features": [t for t in fail_to_pass if not passed(t)],
        "failing_regressions": regressions,
    }


def install_task_tests(repo: Path, tests: Path) -> list[Path]:
    installed = []
    for group in ("feature", "guard"):
        folder = tests / group
        if not folder.is_dir():
            continue
        for source in sorted(folder.glob("test_*.py")):
            destination = repo / "tests" / source.name
            shutil.copyfile(source, destination)
            installed.append(destination)
    return installed


def run_suite(
    repo: Path, tests: Path, results: Path, log: Path, shuffle_seed: int | None = None
) -> dict:
    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": str(tests),
            "SYNORA_RESULTS": str(results),
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    if shuffle_seed is not None:
        env["SYNORA_SHUFFLE_SEED"] = str(shuffle_seed)
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "synora_report",
        "-p",
        "no:cacheprovider",
        "--continue-on-collection-errors",
        "-q",
        "-rN",
        "--tb=short",
        "tests",
    ]
    proc = subprocess.run(
        command, cwd=repo, env=env, capture_output=True, text=True, timeout=TIMEOUT_SEC
    )
    log.write_text(proc.stdout + proc.stderr, encoding="utf-8")
    if not results.exists():
        return {"exitstatus": proc.returncode, "outcomes": {}, "collection_errors": {}}
    return json.loads(results.read_text(encoding="utf-8"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fail_to_pass = json.loads((TESTS / "fail_to_pass.json").read_text(encoding="utf-8"))
    pass_to_pass = json.loads((TESTS / "pass_to_pass.json").read_text(encoding="utf-8"))

    install_task_tests(REPO, TESTS)
    try:
        report = run_suite(REPO, TESTS, OUT / "results.json", OUT / "pytest.log")
    except subprocess.TimeoutExpired:
        report = {
            "exitstatus": -1,
            "outcomes": {},
            "collection_errors": {"timeout": "suite timed out"},
        }

    summary = score(report["outcomes"], fail_to_pass, pass_to_pass)
    summary["collection_errors"] = sorted(report.get("collection_errors", {}))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    numeric = {k: v for k, v in summary.items() if isinstance(v, (int, float))}
    (OUT / "reward.json").write_text(json.dumps(numeric), encoding="utf-8")
    print(json.dumps(numeric))
    return 0


if __name__ == "__main__":
    sys.exit(main())
