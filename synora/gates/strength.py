"""Strength gate: do the task's tests notice a broken implementation?

Two measurements, both taken in the lab image with the reference patch applied:

- patch coverage: which lines the patch added are executed by the feature tests
- kill matrix: for each mutant of the patch (and each clause decoy, when there
  are any), which task tests fail. A variant no test notices has survived.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from synora import docker
from synora.gates.mutation import Mutant, added_lines, generate
from synora.models import TaskBundle
from synora.paths import ASSETS

LAB_RUNNER = Path(__file__).with_name("lab_runner.py")


class Variant(BaseModel):
    id: str
    kind: Literal["mutant", "decoy"]
    file: str
    line: int = 0
    operator: str
    original: str = ""
    mutated: str = ""
    clause: str | None = None


class VariantResult(Variant):
    status: Literal["killed", "survived"]
    how: str = ""
    killed_by: list[str] = Field(default_factory=list)
    seconds: float = 0.0
    triage: str = ""
    aligned: bool | None = Field(
        default=None, description="decoys: caught by a test that names the decoy's clause"
    )


class PatchCoverage(BaseModel):
    executable: int
    covered: int
    missed: dict[str, list[int]] = Field(default_factory=dict)

    @property
    def ratio(self) -> float:
        return self.covered / self.executable if self.executable else 1.0


class StrengthReport(BaseModel):
    coverage: PatchCoverage
    variants: list[VariantResult]
    error: str = ""

    def of_kind(self, kind: str) -> list[VariantResult]:
        return [v for v in self.variants if v.kind == kind]

    @property
    def raw_mutation_score(self) -> float:
        """Share of all mutants that some task test fails on."""
        mutants = self.of_kind("mutant")
        return sum(v.status == "killed" for v in mutants) / len(mutants) if mutants else 1.0

    @property
    def mutation_score(self) -> float:
        """Share of mutants killed among those the contract says a test should catch.

        Equivalent mutants cannot be caught, and outside-contract mutants change behaviour
        no clause asks for, so a fair test suite has no business failing on them.
        """
        excluded = ("equivalent", "outside-contract")
        counted = [v for v in self.of_kind("mutant") if v.triage not in excluded]
        if not counted:
            return 1.0
        return sum(v.status == "killed" for v in counted) / len(counted)

    @property
    def survivors(self) -> list[VariantResult]:
        excluded = ("equivalent", "outside-contract")
        return [v for v in self.variants if v.status == "survived" and v.triage not in excluded]


def patched_sources(source_root: Path, patch: str) -> dict[str, str]:
    """Content of every patched source file after applying `patch` to the base tree."""
    files = sorted(added_lines(patch, prefix=""))
    with tempfile.TemporaryDirectory(prefix="synora-patched-") as tmp:
        root = Path(tmp)
        for rel in files:
            origin = source_root / rel
            if origin.exists():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_bytes(origin.read_bytes())
        (root / "feature.patch").write_text(patch, encoding="utf-8", newline="\n")
        proc = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", "feature.patch"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"patch does not apply to the base tree: {proc.stderr}")
        return {
            rel: (root / rel).read_text(encoding="utf-8") for rel in files if (root / rel).exists()
        }


def patch_coverage(patch: str, measured: dict[str, dict]) -> PatchCoverage:
    executable = covered = 0
    missed: dict[str, list[int]] = {}
    for file, lines in added_lines(patch).items():
        entry = measured.get(file, {"executed": [], "missing": sorted(lines)})
        run, miss = set(entry["executed"]), set(entry["missing"])
        executable += len(lines & (run | miss))
        covered += len(lines & run)
        gaps = sorted(lines & miss)
        if gaps:
            missed[file] = gaps
    return PatchCoverage(executable=executable, covered=covered, missed=missed)


def measure(
    lab_image: str,
    bundle: TaskBundle,
    source_root: Path,
    decoys: list[tuple[Variant, dict[str, str]]] = (),
    mutant_limit: int = 120,
) -> StrengthReport:
    """Run coverage and the kill matrix for `bundle` in the lab image."""
    sources = patched_sources(source_root, bundle.patch)
    mutants: list[Mutant] = generate(sources, bundle.patch, limit=mutant_limit)

    with tempfile.TemporaryDirectory(prefix="synora-lab-") as tmp:
        stage, out = Path(tmp) / "stage", Path(tmp) / "out"
        for group, files in (("feature", bundle.feature_tests), ("guard", bundle.guard_tests)):
            (stage / group).mkdir(parents=True, exist_ok=True)
            for test in files:
                (stage / group / test.name).write_text(test.content, encoding="utf-8", newline="\n")
        (stage / "feature.patch").write_text(bundle.patch, encoding="utf-8", newline="\n")
        (stage / "variants").mkdir()
        out.mkdir()
        out.chmod(0o777)

        described: dict[str, Variant] = {}
        manifest = []
        for mutant in mutants:
            staged = f"variants/{mutant.id}.py"
            (stage / staged).write_text(mutant.source, encoding="utf-8", newline="\n")
            manifest.append({"id": mutant.id, "files": {mutant.file: staged}})
            described[mutant.id] = Variant(
                id=mutant.id,
                kind="mutant",
                file=mutant.file,
                line=mutant.line,
                operator=mutant.operator,
                original=mutant.original,
                mutated=mutant.mutated,
            )
        for variant, files in decoys:
            staged_files = {}
            for index, (rel, content) in enumerate(sorted(files.items())):
                staged = f"variants/{variant.id}-{index}.py"
                (stage / staged).write_text(content, encoding="utf-8", newline="\n")
                staged_files[rel] = staged
            manifest.append({"id": variant.id, "files": staged_files})
            described[variant.id] = variant
        (stage / "variants.json").write_text(json.dumps(manifest), encoding="utf-8")

        docker.run(
            lab_image,
            ["python", "/lab/lab_runner.py"],
            mounts=(
                docker.Mount(ASSETS, "/synora"),
                docker.Mount(LAB_RUNNER, "/lab/lab_runner.py"),
                docker.Mount(stage, "/stage"),
                docker.Mount(out, "/out", read_only=False),
            ),
            user="root",
            workdir="/app",
            timeout=3600,
        )
        result_path = out / "lab.json"
        raw = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}

    coverage = patch_coverage(bundle.patch, raw.get("coverage", {}))
    results = [
        VariantResult(
            **described[entry["id"]].model_dump(),
            status=entry["status"],
            how=entry["how"],
            killed_by=entry["killed_by"],
            seconds=entry["seconds"],
        )
        for entry in raw.get("variants", [])
    ]
    error = raw.get("error", "" if raw else "lab run produced no report")
    return StrengthReport(coverage=coverage, variants=results, error=error)
