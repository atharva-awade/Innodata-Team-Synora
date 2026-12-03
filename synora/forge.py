"""The factory: from repository map to validated task packages.

ideate (per axis) -> contract -> instruction
                             -> tests          (never sees the patch)
                             -> implementation (never sees the tests)
execution gate -> referee-driven repair rounds -> upstream-absence gate
-> package -> harbor lint / nop / oracle
"""

from __future__ import annotations

import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from synora.authoring.authors import (
    Authors,
    Candidate,
    Edit,
    EditList,
    TestDraft,
    render_instruction,
)
from synora.authoring.context import RepoView
from synora.baseline import load_baseline
from synora.cartography import load_cartography
from synora.gates.execution import ExecutionVerdict, SuiteOutcome, judge, run_once
from synora.gates.mutation import added_lines
from synora.gates.strength import StrengthReport, Variant, measure, patched_sources
from synora.gates.traceability import Corpus, TraceReport, clause_tags, trace
from synora.gates.upstream import (
    UpstreamVerdict,
    build_upstream_image,
    check_upstream,
    upstream_head,
)
from synora.harbor.images import build_environment_image
from synora.lab import build_lab_image
from synora.ledger import Ledger
from synora.llm import Cassette, ModelClient, resolve_models
from synora.models import Contract, TaskBundle, TestFile
from synora.paths import CACHE, RUNS
from synora.source import export_source
from synora.target import CLICK, Target
from synora.text import collection_summary, failure_block
from synora.workspace import Workspace

MAX_ROUNDS = 5
QUALITY_REVISIONS = 1
MUTATION_FLOOR = 0.6
SHUFFLE_SEEDS = (1013, 2027)


class RunManifest(BaseModel):
    run_id: str
    target: str
    base_commit: str
    upstream_commit: str
    models: dict[str, str]
    axes: list[str]
    created: str


class Round(BaseModel):
    number: int
    problems: list[str]
    actions: list[str]


class CandidateResult(BaseModel):
    axis: str
    slug: str
    title: str
    status: Literal["accepted", "rejected"]
    reason: str = ""
    gate: str = Field(default="", description="the gate that rejected the candidate")
    rounds: list[Round] = Field(default_factory=list)
    bundle: TaskBundle | None = None
    trace: TraceReport | None = None
    strength: StrengthReport | None = None
    upstream: UpstreamVerdict | None = None


def untested_clauses(contract: Contract, test_source: str) -> list[str]:
    try:
        tagged = {c for ids in clause_tags(test_source).values() for c in ids}
    except SyntaxError:
        return [c.id for c in contract.clauses]
    return [c.id for c in contract.clauses if c.id not in tagged]


class Factory:
    def __init__(self, run_id: str, mode: Literal["live", "replay"], target: Target = CLICK):
        self.target = target
        self.run_dir = RUNS / run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ledger = Ledger(self.run_dir / "ledger.jsonl")
        self.client = ModelClient(Cassette(self.run_dir / "cassette", mode), self.ledger)
        self.mode = mode
        self.manifest = self._manifest(run_id)
        source = export_source(target)
        self.view = RepoView(source, target, load_cartography(target))
        self.authors = Authors(self.client, self.manifest.models, self.view)
        self.baseline = load_baseline(target)
        self.image = build_environment_image(target)
        self.lab_image = build_lab_image(target)
        self.corpus = Corpus(source, target.package)
        self._upstream_image: str | None = None
        self._lock = threading.Lock()

    def _manifest(self, run_id: str) -> RunManifest:
        path = self.run_dir / "manifest.json"
        if path.exists():
            return RunManifest.model_validate_json(path.read_text(encoding="utf-8"))
        if self.mode == "replay":
            raise FileNotFoundError(f"replay needs {path}")
        from google import genai  # noqa: F401  (fails early when the SDK is missing)

        models = resolve_models(self._list_models())
        manifest = RunManifest(
            run_id=run_id,
            target=self.target.name,
            base_commit=self.target.commit,
            upstream_commit=upstream_head(self.target),
            models=models,
            axes=[name for name, _, _ in self.target.axes],
            created=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        return manifest

    def _list_models(self) -> list[str]:
        sdk = self.client._sdk()
        return [m.name for m in sdk.models.list()]

    def upstream_image(self) -> str:
        with self._lock:
            if self._upstream_image is None:
                self._upstream_image = build_upstream_image(
                    self.target, self.manifest.upstream_commit
                )
            return self._upstream_image

    # ---- ideation -----------------------------------------------------------------

    def ideate(self, axes: list[str], per_axis: int) -> list[tuple[str, Candidate]]:
        chosen: list[tuple[str, Candidate]] = []
        for axis in axes:
            avoid = [f"{c.title} ({a})" for a, c in chosen]
            candidates = self.authors.ideate(axis, avoid)
            existing = set(self.view.carto.exports)
            fresh = [c for c in candidates if not _names_exist(c, existing)]
            for candidate in fresh[:per_axis]:
                chosen.append((axis, candidate))
                self.ledger.event(
                    "ideate", "chosen", task=candidate.slug, axis=axis, title=candidate.title
                )
            for candidate in candidates:
                if candidate not in fresh:
                    self.ledger.event(
                        "ideate",
                        "dropped",
                        task=candidate.slug,
                        axis=axis,
                        reason="proposes a public name that already exists",
                    )
        return chosen

    # ---- one candidate --------------------------------------------------------------

    def build(self, axis: str, candidate: Candidate) -> CandidateResult:
        try:
            contract = self.authors.contract(candidate, axis)
        except Exception as exc:
            return self._reject(axis, candidate, f"contract failed: {exc}")
        self.ledger.event("contract", "drafted", task=contract.slug, clauses=len(contract.clauses))

        background = self.authors.background(contract)
        instruction = render_instruction(contract, background)
        tests = self.authors.tests(contract, instruction)
        edits = self.authors.implement(contract, instruction)
        workspace = Workspace(self.view.root, CACHE / "work" / contract.slug)
        rounds: list[Round] = []
        quality_revisions = 0
        accepted: tuple[TaskBundle, ExecutionVerdict, TraceReport, StrengthReport] | None = None

        for number in range(1, MAX_ROUNDS + 1):
            problems: list[str] = []
            test_feedback: list[str] = []
            impl_feedback: list[str] = []

            report = trace(contract, instruction, tests.feature_module, self.corpus)
            if not report.ok:
                problems.append("traceability: " + report.feedback().splitlines()[0])
                test_feedback.append(report.feedback())

            workspace.reset()
            apply_problems = workspace.apply(edits.edits)
            patch = workspace.diff() if not apply_problems else ""
            if apply_problems or not patch.strip():
                problems.extend(apply_problems or ["the edits changed nothing"])
                impl_feedback.append("\n".join(apply_problems or ["Your edits changed nothing."]))
            else:
                bundle = self._bundle(contract, instruction, patch, tests)
                base = run_once(self.image, bundle, apply_patch=False, label="base")
                patched = run_once(self.image, bundle, apply_patch=True, label="patched")
                verdict = judge(bundle, base, patched, self.baseline.stable_passing)
                problems.extend(verdict.problems)
                if verdict.ok and report.ok:
                    self.ledger.event("gate", "execution_passed", task=contract.slug, round=number)
                    strength = self._strength(contract, bundle)
                    advice = _quality_feedback(report, strength)
                    if advice and quality_revisions < QUALITY_REVISIONS and number < MAX_ROUNDS:
                        quality_revisions += 1
                        problems.append(
                            f"strength: {len(strength.survivors)} broken variants went unnoticed"
                        )
                        test_feedback.append(advice)
                    else:
                        accepted = (bundle, verdict, report, strength)
                        rounds.append(Round(number=number, problems=problems, actions=["accepted"]))
                        break
                else:
                    self._route(
                        contract,
                        tests,
                        bundle,
                        base,
                        patched,
                        verdict,
                        patch,
                        test_feedback,
                        impl_feedback,
                    )

            actions = []
            if test_feedback:
                actions.append("tests revised")
                tests = self.authors.tests(contract, instruction, "\n\n".join(test_feedback))
            if impl_feedback:
                actions.append("implementation revised")
                edits = self.authors.implement(contract, instruction, "\n\n".join(impl_feedback))
            rounds.append(Round(number=number, problems=problems[:30], actions=actions))
            self.ledger.event(
                "repair",
                "round",
                task=contract.slug,
                round=number,
                problems=problems[:10],
                actions=actions,
            )

        if accepted is None:
            return self._outcome(
                axis,
                contract,
                "rejected",
                rounds,
                reason="did not pass the execution and traceability gates within the repair budget",
                gate="execution",
            )
        bundle, verdict, report, strength = accepted
        bundle.fail_to_pass = verdict.fail_to_pass
        bundle.pass_to_pass = verdict.pass_to_pass

        if strength.error or strength.mutation_score < MUTATION_FLOOR:
            return self._outcome(
                axis,
                contract,
                "rejected",
                rounds,
                bundle=bundle,
                trace=report,
                strength=strength,
                reason=strength.error
                or f"tests miss too many broken implementations ({strength.mutation_score:.0%})",
                gate="strength",
            )

        unstable = self._shuffled(bundle)
        if unstable:
            return self._outcome(
                axis,
                contract,
                "rejected",
                rounds,
                bundle=bundle,
                trace=report,
                strength=strength,
                reason="results depend on test order: " + ", ".join(unstable[:5]),
                gate="order",
            )

        upstream = check_upstream(bundle, self.upstream_image(), self.manifest.upstream_commit)
        self.ledger.event(
            "gate",
            "upstream",
            task=contract.slug,
            ok=upstream.ok,
            passing_upstream=upstream.passing_upstream,
            commit=upstream.upstream_commit,
        )
        bundle.metrics = task_metrics(bundle, rounds, strength, verdict)
        status = "accepted" if upstream.ok else "rejected"
        return self._outcome(
            axis,
            contract,
            status,
            rounds,
            bundle=bundle,
            trace=report,
            strength=strength,
            upstream=upstream,
            reason="" if upstream.ok else "feature tests already pass on upstream main",
            gate="" if upstream.ok else "upstream",
        )

    # ---- gates that run after the execution gate -------------------------------------

    def _strength(self, contract: Contract, bundle: TaskBundle) -> StrengthReport:
        """Mutants of the patch plus one decoy per clause, then triage of what survived."""
        sources = patched_sources(self.view.root, bundle.patch)
        decoys = self._decoys(contract, {k: v for k, v in sources.items() if k.startswith("src/")})
        strength = measure(self.lab_image, bundle, self.view.root, decoys=decoys)
        tags = clause_tags(bundle.feature_tests[0].content)
        for variant in strength.of_kind("decoy"):
            names = {t.rsplit("::", 1)[-1].split("[", 1)[0] for t in variant.killed_by}
            variant.aligned = any(variant.clause in tags.get(n, []) for n in names)

        survivors = [v for v in strength.of_kind("mutant") if v.status == "survived"]
        if survivors:
            listing = [
                {"id": v.id, "file": v.file, "line": v.line, "from": v.original, "to": v.mutated}
                for v in survivors
            ]
            rulings = {
                r.id: r for r in self.authors.triage(contract, bundle.patch, listing).rulings
            }
            for variant in survivors:
                ruling = rulings.get(variant.id)
                if ruling:
                    variant.triage = ruling.verdict
                    variant.clause = ruling.clause or None
                    variant.how = ruling.hint
        self.ledger.event(
            "gate",
            "strength",
            task=contract.slug,
            mutants=len(strength.of_kind("mutant")),
            mutation_score=round(strength.mutation_score, 3),
            decoys=len(strength.of_kind("decoy")),
            decoys_killed=sum(v.status == "killed" for v in strength.of_kind("decoy")),
            patch_coverage=round(strength.coverage.ratio, 3),
        )
        return strength

    def _decoys(
        self, contract: Contract, sources: dict[str, str]
    ) -> list[tuple[Variant, dict[str, str]]]:
        decoys = []
        for clause in contract.clauses:
            try:
                edits = self.authors.decoy(contract, clause.id, sources)
            except Exception as exc:
                self.ledger.event(
                    "decoy", "failed", task=contract.slug, clause=clause.id, error=str(exc)[:300]
                )
                continue
            files, problems = apply_in_memory(sources, edits.edits)
            if problems or not files:
                self.ledger.event(
                    "decoy", "unusable", task=contract.slug, clause=clause.id, problems=problems[:3]
                )
                continue
            variant = Variant(
                id=f"d-{clause.id.lower()}",
                kind="decoy",
                file=", ".join(sorted(files)),
                operator="clause-decoy",
                original=edits.notes.strip()[:300],
                clause=clause.id,
            )
            decoys.append((variant, files))
        return decoys

    def _shuffled(self, bundle: TaskBundle) -> list[str]:
        """Tests whose outcome changes when the suite runs in a different order."""
        expected = set(bundle.fail_to_pass) | set(bundle.pass_to_pass)
        unstable: set[str] = set()
        for seed in SHUFFLE_SEEDS:
            outcome = run_once(
                self.image, bundle, apply_patch=True, label=f"shuffle-{seed}", seed=seed
            )
            unstable.update(t for t in expected if outcome.outcomes.get(t) != "passed")
        self.ledger.event(
            "gate",
            "order",
            task=bundle.contract.slug,
            seeds=list(SHUFFLE_SEEDS),
            unstable=sorted(unstable)[:20],
        )
        return sorted(unstable)

    def _bundle(
        self, contract: Contract, instruction: str, patch: str, tests: TestDraft
    ) -> TaskBundle:
        stem = contract.slug.replace("-", "_")
        guard = [TestFile(name=f"test_guard_{stem}.py", content=tests.guard_module)]
        return TaskBundle(
            contract=contract,
            instruction=instruction,
            patch=patch,
            feature_tests=[TestFile(name=f"test_feature_{stem}.py", content=tests.feature_module)],
            guard_tests=guard if tests.guard_module.strip() else [],
        )

    def _route(
        self,
        contract: Contract,
        tests: TestDraft,
        bundle: TaskBundle,
        base: SuiteOutcome,
        patched: SuiteOutcome,
        verdict: ExecutionVerdict,
        patch: str,
        test_feedback: list[str],
        impl_feedback: list[str],
    ) -> None:
        """Send each failure to the author who has to fix it."""
        feature_file = f"tests/{bundle.feature_tests[0].name}"
        broken_modules = {k: v for k, v in patched.collection_errors.items() if "test_" in k}
        if broken_modules:
            test_feedback.append(
                "The test modules failed to import or collect with the implementation applied:\n"
                + collection_summary(broken_modules)
            )

        already = [t for t in verdict.feature_ids if base.outcomes.get(t) == "passed"]
        if already:
            test_feedback.append(
                "These tests already pass on the unmodified library, so they do not test the "
                "new behaviour:\n" + "\n".join(already)
            )

        guards = [p for p in verdict.problems if p.startswith("guard test")]
        if guards:
            details = [failure_block(base.log, p.split(": ", 1)[1]) for p in guards[:4]]
            test_feedback.append(
                "Guard tests must pass on the unmodified library and after the change:\n"
                + "\n\n".join(details)
            )

        regressions = [p.split(": ", 1)[1] for p in verdict.problems if p.startswith("regression")]
        if regressions:
            impl_feedback.append(
                "Your change breaks existing tests that must keep passing:\n"
                + "\n\n".join(failure_block(patched.log, t) for t in regressions[:4])
            )

        failing = [t for t in verdict.feature_ids if patched.outcomes.get(t) != "passed"]
        if not failing:
            return
        failure = "\n\n".join(failure_block(patched.log, t) for t in failing[:5])
        ruling = self.authors.referee(contract, tests.feature_module, failure, patch)
        self.ledger.event(
            "referee",
            "ruling",
            task=contract.slug,
            side=ruling.side,
            clauses=ruling.clauses,
        )
        if ruling.side == "tests":
            test_feedback.append(
                f"Tests that fail against a correct implementation ({', '.join(ruling.clauses)}):\n"
                + "\n".join(failing)
                + f"\nReason: {ruling.reason}"
            )
        elif ruling.side == "implementation":
            impl_feedback.append(
                f"The implementation breaks {', '.join(ruling.clauses)}. {ruling.reason}\n"
                f"Failing checks in {feature_file}:\n{failure}"
            )
        else:
            test_feedback.append(
                f"Clarified contract reading: {ruling.clause_fix}\n{ruling.reason}"
            )
            impl_feedback.append(
                f"Clarified contract reading: {ruling.clause_fix}\n{ruling.reason}"
            )

    def _outcome(
        self,
        axis: str,
        contract: Contract,
        status: Literal["accepted", "rejected"],
        rounds: list[Round],
        reason: str = "",
        **parts,
    ) -> CandidateResult:
        if status == "rejected":
            self.ledger.event(
                "candidate", "rejected", task=contract.slug, reason=reason, gate=parts.get("gate")
            )
        else:
            self.ledger.event("candidate", "accepted", task=contract.slug)
        return CandidateResult(
            axis=axis,
            slug=contract.slug,
            title=contract.title,
            status=status,
            reason=reason,
            rounds=rounds,
            **parts,
        )

    def _reject(
        self, axis: str, candidate: Candidate, reason: str, gate: str = "contract"
    ) -> CandidateResult:
        self.ledger.event("candidate", "rejected", task=candidate.slug, reason=reason, gate=gate)
        return CandidateResult(
            axis=axis,
            slug=candidate.slug,
            title=candidate.title,
            status="rejected",
            reason=reason,
            gate=gate,
        )

    # ---- whole run ------------------------------------------------------------------

    def run(
        self, axes: list[str] | None = None, per_axis: int = 1, workers: int = 3
    ) -> list[CandidateResult]:
        axes = axes or self.manifest.axes
        chosen = self.ideate(axes, per_axis)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda pair: self._safe_build(*pair), chosen))
        out = self.run_dir / "candidates"
        out.mkdir(exist_ok=True)
        for result in results:
            (out / f"{result.slug}.json").write_text(
                result.model_dump_json(indent=1), encoding="utf-8"
            )
        summary = {
            "accepted": [r.slug for r in results if r.status == "accepted"],
            "rejected": {r.slug: r.reason for r in results if r.status == "rejected"},
            "usage": self.client.usage.model_dump(),
        }
        (self.run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return results

    def _safe_build(self, axis: str, candidate: Candidate) -> CandidateResult:
        try:
            return self.build(axis, candidate)
        except Exception as exc:
            return self._reject(axis, candidate, f"{type(exc).__name__}: {exc}"[:500], "error")


def _names_exist(candidate: Candidate, exports: set[str]) -> bool:
    """True when the proposal's headline name is already a public export."""
    words = re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)", candidate.behaviour + " " + candidate.title)
    new_classes = [w for w in words if w[:1].isupper()]
    return any(w in exports for w in new_classes) and not any(w not in exports for w in new_classes)


def load_results(run_dir: Path) -> list[CandidateResult]:
    folder = run_dir / "candidates"
    return [
        CandidateResult.model_validate_json(p.read_text(encoding="utf-8"))
        for p in sorted(folder.glob("*.json"))
    ]


def edits_summary(edits: EditList) -> str:
    return "\n".join(sorted({e.file for e in edits.edits}))


def apply_in_memory(sources: dict[str, str], edits: list[Edit]) -> tuple[dict[str, str], list[str]]:
    """Apply search-and-replace edits to in-memory files; return the changed files."""
    changed: dict[str, str] = {}
    problems: list[str] = []
    for number, edit in enumerate(edits, start=1):
        current = changed.get(edit.file, sources.get(edit.file))
        if current is None:
            problems.append(f"edit {number}: {edit.file} is not an implementation file")
            continue
        hits = current.count(edit.search) if edit.search else 0
        if hits != 1:
            problems.append(f"edit {number}: search text matches {hits} times in {edit.file}")
            continue
        changed[edit.file] = current.replace(edit.search, edit.replace, 1)
    changed = {k: v for k, v in changed.items() if v != sources.get(k)}
    return changed, problems


def _quality_feedback(report: TraceReport, strength: StrengthReport) -> str:
    """Advice for the test author after the gates pass, phrased without implementation code."""
    parts = []
    if report.ungrounded_literals:
        parts.append(report.feedback())
    hints = [
        f"{v.clause}: {v.how}"
        for v in strength.of_kind("mutant")
        if v.status == "survived" and v.triage == "missing-test" and v.how
    ]
    if hints:
        parts.append(
            "A reviewer found behaviour the contract requires that no test checks yet:\n"
            + "\n".join(f"- {h}" for h in dict.fromkeys(hints))
        )
    decoys = [v for v in strength.of_kind("decoy") if v.status == "survived"]
    if decoys:
        parts.append(
            "These wrong implementations pass every test. Add checks that reject them:\n"
            + "\n".join(f"- {v.clause}: {v.original}" for v in decoys)
        )
    return "\n\n".join(parts)


def task_metrics(
    bundle: TaskBundle, rounds: list[Round], strength: StrengthReport, verdict: ExecutionVerdict
) -> dict[str, float | int | str]:
    mutants = strength.of_kind("mutant")
    decoys = strength.of_kind("decoy")
    added = added_lines(bundle.patch, prefix="")
    return {
        "clauses": len(bundle.contract.clauses),
        "feature_tests": len(verdict.fail_to_pass),
        "guard_tests": len(verdict.guard_ids),
        "regression_tests": len(verdict.pass_to_pass) - len(verdict.guard_ids),
        "repair_rounds": len(rounds),
        "patch_files": len(added),
        "patch_lines_added": sum(len(v) for v in added.values()),
        "patch_coverage": round(strength.coverage.ratio, 3),
        "mutants": len(mutants),
        "mutants_killed": sum(v.status == "killed" for v in mutants),
        "mutants_equivalent": sum(v.triage == "equivalent" for v in mutants),
        "mutation_score": round(strength.mutation_score, 3),
        "mutation_score_raw": round(strength.raw_mutation_score, 3),
        "decoys": len(decoys),
        "decoys_killed": sum(v.status == "killed" for v in decoys),
        "decoys_caught_by_own_clause": sum(bool(v.aligned) for v in decoys),
        "shuffle_seeds": len(SHUFFLE_SEEDS),
    }
