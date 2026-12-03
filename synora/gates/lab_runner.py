"""Runs inside the lab image. Measures how strong a task's tests are.

    1. apply the reference patch and install the task tests
    2. run the feature tests under coverage
    3. run feature and guard tests once more as a reference (all must pass)
    4. for each variant (a mutant or a decoy), swap its files in, run the task
       tests, record which tests fail, and swap the reference files back

Inputs come from /stage, results go to /out/lab.json.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/synora")
import grade

APP, STAGE, OUT = Path("/app"), Path("/stage"), Path("/out")
VARIANT_TIMEOUT = 120


def task_test_files() -> list[str]:
    names = [p.name for group in ("feature", "guard") for p in sorted((STAGE / group).glob("*.py"))]
    return [f"tests/{name}" for name in names]


def feature_test_files() -> list[str]:
    return [f"tests/{p.name}" for p in sorted((STAGE / "feature").glob("test_*.py"))]


def run_tests(files: list[str], results: Path, timeout: int) -> tuple[str, dict[str, str]]:
    env = {**os.environ, "SYNORA_RESULTS": str(results), "PYTHONPATH": "/synora"}
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "synora_report",
        "-p",
        "no:cacheprovider",
        "-q",
        "--tb=no",
        "--no-header",
        *files,
    ]
    try:
        subprocess.run(command, cwd=APP, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", {}
    if not results.exists():
        return "crashed", {}
    report = json.loads(results.read_text(encoding="utf-8"))
    if report.get("collection_errors"):
        return "crashed", report["outcomes"]
    return "ran", report["outcomes"]


def coverage(files: list[str]) -> dict:
    data = OUT / ".coverage"
    env = {**os.environ, "PYTHONPATH": "/synora"}
    base = [sys.executable, "-m", "coverage"]
    subprocess.run(
        [
            *base,
            "run",
            f"--data-file={data}",
            "--source=/app/src",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--tb=no",
            *files,
        ],
        cwd=APP,
        env=env,
        capture_output=True,
    )
    target = OUT / "coverage.json"
    subprocess.run(
        [*base, "json", f"--data-file={data}", "-o", str(target)],
        cwd=APP,
        env=env,
        capture_output=True,
    )
    if not target.exists():
        return {}
    files_report = json.loads(target.read_text(encoding="utf-8")).get("files", {})
    return {
        name.removeprefix("/app/"): {
            "executed": entry["executed_lines"],
            "missing": entry["missing_lines"],
        }
        for name, entry in files_report.items()
    }


def main() -> None:
    applied = subprocess.run(
        [
            "git",
            "-c",
            "safe.directory=/app",
            "apply",
            "--whitespace=nowarn",
            str(STAGE / "feature.patch"),
        ],
        cwd=APP,
        capture_output=True,
        text=True,
    )
    if applied.returncode != 0:
        (OUT / "lab.json").write_text(json.dumps({"error": applied.stderr}), encoding="utf-8")
        return
    grade.install_task_tests(APP, STAGE)
    tests = task_test_files()
    report: dict = {"coverage": coverage(feature_test_files())}

    status, reference = run_tests(tests, OUT / "reference.json", VARIANT_TIMEOUT * 2)
    report["reference"] = reference
    if status != "ran" or any(v != "passed" for v in reference.values()):
        report["error"] = "task tests do not all pass on the reference patch"
        (OUT / "lab.json").write_text(json.dumps(report), encoding="utf-8")
        return

    variants = json.loads((STAGE / "variants.json").read_text(encoding="utf-8"))
    results = []
    for variant in variants:
        originals = {rel: (APP / rel).read_bytes() for rel in variant["files"]}
        for rel, staged in variant["files"].items():
            shutil.copyfile(STAGE / staged, APP / rel)
        started = time.monotonic()
        status, outcomes = run_tests(tests, OUT / f"v-{variant['id']}.json", VARIANT_TIMEOUT)
        for rel, content in originals.items():
            (APP / rel).write_bytes(content)
        failed = sorted(t for t, v in outcomes.items() if v != "passed")
        results.append(
            {
                "id": variant["id"],
                "status": "survived" if status == "ran" and not failed else "killed",
                "how": status if status != "ran" else ("tests failed" if failed else ""),
                "killed_by": failed,
                "seconds": round(time.monotonic() - started, 2),
            }
        )
    report["variants"] = results
    (OUT / "lab.json").write_text(json.dumps(report), encoding="utf-8")


if __name__ == "__main__":
    main()
