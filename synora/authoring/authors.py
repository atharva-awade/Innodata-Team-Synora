"""The authors. Each one gets its own context and never sees another's output
unless a referee decides it has to."""

from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, Field

from synora.authoring import prompts
from synora.authoring.context import RepoView
from synora.llm import LLMRequest, ModelClient
from synora.models import Clause, Contract, Example


class Candidate(BaseModel):
    slug: str = Field(description="lowercase kebab-case, 3 to 40 characters")
    title: str
    user_story: str
    behaviour: str = Field(description="what changes, concretely, in 3 to 6 sentences")
    extension_point: str = Field(
        description="the base class, hook or constructor knob it builds on"
    )
    touched_symbols: list[str] = Field(description="existing qualified names likely to change")
    why_new: str = Field(description="why this does not exist in this version yet")
    estimated_lines: int


class CandidateList(BaseModel):
    candidates: list[Candidate]


class ContractDraft(BaseModel):
    title: str
    summary: str
    motivation: str
    interface: list[str]
    clauses: list[Clause]
    examples: list[Example]
    non_goals: list[str]
    touched_symbols: list[str]


class TestDraft(BaseModel):
    __test__ = False

    feature_module: str = Field(description="full source of the feature test module")
    guard_module: str = Field(description="full source of the guard test module")


class Review(BaseModel):
    # No docstring: it would enter the JSON schema and so every review's cassette key.
    premise_true: bool
    default_preserved: bool
    design_sound: bool
    realism: int = Field(ge=1, le=5)
    notes: str = ""

    @property
    def flags(self) -> list[str]:
        names = ("premise_true", "default_preserved", "design_sound")
        return [name for name in names if not getattr(self, name)]


class Edit(BaseModel):
    file: str = Field(description="path relative to the repository root, e.g. src/click/types.py")
    search: str
    replace: str


class EditList(BaseModel):
    edits: list[Edit]
    notes: str = ""


class MutantRuling(BaseModel):
    id: str
    verdict: Literal["equivalent", "outside-contract", "missing-test"]
    clause: str = ""
    hint: str = Field(default="", description="for missing-test: input and expected result")


class TriageList(BaseModel):
    rulings: list[MutantRuling]


class RefereeVerdict(BaseModel):
    side: Literal["tests", "implementation", "contract"]
    clauses: list[str]
    reason: str
    clause_fix: str = ""


def _contract_text(contract: Contract) -> str:
    return json.dumps(
        contract.model_dump(exclude={"touched_symbols"}), indent=1, ensure_ascii=False
    )


class Authors:
    def __init__(
        self,
        client: ModelClient,
        models: dict[str, str],
        view: RepoView,
        thinking: dict[str, str] | None = None,
        ambition: str = "standard",
    ):
        self.client = client
        self.models = models
        self.view = view
        self.thinking = thinking or {}
        self.hard = ambition == "hard"

    def _request(
        self, role: str, system: str, prompt: str, tier: str = "strong", **kw
    ) -> LLMRequest:
        return LLMRequest(
            role=role,
            model=self.models[tier],
            system=system,
            prompt=prompt,
            thinking=self.thinking.get(tier),
            **kw,
        )

    def ideate(self, axis: str, avoid: list[str], count: int = 3) -> list[Candidate]:
        modules = self.view.axis_modules(axis)
        prompt = "\n\n".join(
            [
                f"Library: {self.view.target.name} at {self.view.target.tag}.",
                f"Behaviour axis: {axis} ({self.view.axis_description(axis)}).",
                f"Propose {count} distinct features on this axis, best first.",
                "Public names exported by the package:\n" + self.view.exports(),
                "Extension points in the relevant modules:\n" + self.view.seams_for(modules),
                "Public outline of the relevant modules:\n"
                + "\n\n".join(self.view.outline(m) for m in modules),
                "Recent changelog (shows what already exists and the house style):\n"
                + self.view.changelog(),
                "Already proposed for other axes, do not overlap with these:\n"
                + ("\n".join(f"- {a}" for a in avoid) or "- none"),
            ]
        )
        system = prompts.IDEATION + (prompts.HARD_IDEATION if self.hard else "")
        request = self._request(f"ideate-{axis}", system, prompt, temperature=0.7)
        candidates = self.client.complete_json(request, CandidateList).candidates
        if self.hard:
            # Prefer the proposals that reach across the most modules; the order is
            # otherwise the model's own ranking.
            candidates.sort(key=lambda c: -len(self.view.files_for_symbols(c.touched_symbols)))
        return candidates

    def contract(self, candidate: Candidate, axis: str) -> Contract:
        files = self.view.files_for_symbols(candidate.touched_symbols) or [
            self.view.module_file(m) for m in self.view.axis_modules(axis)
        ]
        sources = "\n\n".join(f"# {f}\n{self.view.read(f)}" for f in files[:3])
        prompt = "\n\n".join(
            [
                "Feature proposal:\n" + candidate.model_dump_json(indent=1),
                "Current source of the files it touches:\n" + sources,
            ]
        )
        system = prompts.CONTRACT + (prompts.HARD_CONTRACT if self.hard else "")
        draft = self.client.complete_json(
            self._request(f"contract-{candidate.slug}", system, prompt), ContractDraft
        )
        return Contract(slug=_slug(candidate.slug), axis=axis, **draft.model_dump())

    def background(self, contract: Contract) -> str:
        prompt = f"{contract.title}\n\n{contract.summary}\n\nMotivation: {contract.motivation}"
        request = self._request(
            f"background-{contract.slug}", prompts.BACKGROUND, prompt, tier="fast", temperature=0.4
        )
        return self.client.complete(request).text.strip()

    def tests(self, contract: Contract, instruction: str, feedback: str = "") -> TestDraft:
        modules = sorted({s.rsplit(".", 1)[0] for s in contract.touched_symbols if "." in s})
        modules = [m for m in modules if m.count(".") == 1] or self.view.axis_modules(contract.axis)
        parts = [
            "Contract:\n" + _contract_text(contract),
            "Instruction the implementer receives:\n" + instruction,
            "Existing tests, for style and fixtures:\n" + self.view.test_examples(modules),
            f"Name the feature module tests/test_feature_{contract.slug.replace('-', '_')}.py "
            "and the guard module tests/test_guard_"
            f"{contract.slug.replace('-', '_')}.py (you only return their source).",
        ]
        if feedback:
            parts.append("A referee reviewed your previous tests:\n" + feedback)
        request = self._request(f"tests-{contract.slug}", prompts.TESTS, "\n\n".join(parts))
        return self.client.complete_json(request, TestDraft)

    def implement(self, contract: Contract, instruction: str, feedback: str = "") -> EditList:
        files = self.view.files_for_symbols(contract.touched_symbols) or [
            self.view.module_file(m) for m in self.view.axis_modules(contract.axis)
        ]
        init = self.view.module_file(self.view.target.package)
        if init not in files:
            files.append(init)
        sources = "\n\n".join(f"# {f}\n{self.view.read(f)}" for f in files[:4])
        parts = [
            "Contract:\n" + _contract_text(contract),
            "Instruction:\n" + instruction,
            "Files you may edit (current content):\n" + sources,
        ]
        if feedback:
            parts.append("Your previous attempt was checked and needs changes:\n" + feedback)
        request = self._request(f"implement-{contract.slug}", prompts.IMPLEMENT, "\n\n".join(parts))
        return self.client.complete_json(request, EditList)

    def referee(
        self, contract: Contract, test_source: str, failure: str, patch: str
    ) -> RefereeVerdict:
        prompt = "\n\n".join(
            [
                "Contract:\n" + _contract_text(contract),
                "Test module:\n" + test_source,
                "Failure output (with the implementation applied):\n" + failure,
                "Implementation diff:\n" + patch[:20000],
            ]
        )
        request = self._request(f"referee-{contract.slug}", prompts.REFEREE, prompt, tier="fast")
        return self.client.complete_json(request, RefereeVerdict)

    def decoy(self, contract: Contract, clause: str, sources: dict[str, str]) -> EditList:
        prompt = "\n\n".join(
            [
                "Contract:\n" + _contract_text(contract),
                f"Clause to break: {clause}",
                "Reference implementation files:\n"
                + "\n\n".join(f"# {path}\n{text}" for path, text in sorted(sources.items())),
            ]
        )
        request = self._request(
            f"decoy-{contract.slug}-{clause}", prompts.DECOY, prompt, tier="fast", temperature=0.5
        )
        return self.client.complete_json(request, EditList)

    def triage(self, contract: Contract, patch: str, survivors: list[dict]) -> TriageList:
        prompt = "\n\n".join(
            [
                "Contract:\n" + _contract_text(contract),
                "Reference implementation diff:\n" + patch[:20000],
                "Mutants no test detected:\n" + json.dumps(survivors, indent=1),
            ]
        )
        request = self._request(f"triage-{contract.slug}", prompts.TRIAGE, prompt)
        return self.client.complete_json(request, TriageList)

    def review(self, contract: Contract, instruction: str, patch: str) -> Review:
        """Maintainer review. Sees the instruction, current source and patch; never tests."""
        target = self.view.target
        prompt = "\n\n".join(
            [
                "Task instruction:\n" + instruction,
                "Current source of the code the patch touches:\n" + self.view.patch_context(patch),
                "Reference patch:\n" + patch,
            ]
        )
        request = self._request(
            f"review-{contract.slug}",
            prompts.REVIEWER.format(library=target.name, tag=target.tag),
            prompt,
            temperature=0.0,
        )
        return self.client.complete_json(request, Review)


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40].rstrip("-") or "feature"


def render_instruction(contract: Contract, background: str) -> str:
    lines = [
        f"# {contract.title}",
        "",
        background.strip(),
        "",
        "## What to build",
        "",
        contract.summary.strip(),
    ]
    if contract.interface:
        lines += ["", "## Interface", ""]
        lines += [f"- `{item}`" for item in contract.interface]
    lines += ["", "## Requirements", ""]
    for index, clause in enumerate(contract.clauses, start=1):
        lines.append(f"{index}. {clause.text.strip()}")
    if contract.examples:
        lines += ["", "## Examples"]
        for example in contract.examples:
            fence = "console" if example.language == "console" else "python"
            lines += ["", example.title.strip(), "", f"```{fence}", example.code.strip("\n"), "```"]
    if contract.non_goals:
        lines += ["", "## Out of scope", ""]
        lines += [f"- {item}" for item in contract.non_goals]
    lines += [
        "",
        "## Notes",
        "",
        "- Existing behaviour that the requirements above do not mention must stay the same.",
        "- The change belongs in the library source under `src/`. Tests and docs are optional.",
    ]
    return "\n".join(lines) + "\n"
