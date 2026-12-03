"""Traceability gate: clauses, tests and instruction must line up both ways.

Forward:  every clause has at least one test named after it.
Backward: every feature test names a clause that exists, and everything a test
          depends on is something the implementer was told about:
          - a new public name (`click.X`, `from click import X`, a new keyword
            argument to a click call) must appear in the instruction;
          - a message or output literal the test asserts on must appear in the
            instruction or already exist in the library.

A test that needs a name or a message the instruction never mentions grades the
agent on a guess. Published benchmarks fail most often in exactly this way.
"""

from __future__ import annotations

import ast
import builtins
import re
from pathlib import Path

from pydantic import BaseModel, Field

from synora.models import Contract

CLAUSE_TEST = re.compile(r"^test_((?:c\d+_)+)")
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class Corpus:
    """Identifiers and text of the base tree, to tell new names from existing ones."""

    def __init__(self, root: Path, package: str):
        self.package = package
        texts = [
            p.read_text(encoding="utf-8", errors="replace")
            for folder in ("src", "tests")
            for p in sorted((root / folder).rglob("*.py"))
        ]
        self.identifiers = set(_WORD.findall("\n".join(texts))) | set(dir(builtins))
        self.text = _squash("\n".join(texts))


class TraceReport(BaseModel):
    clause_tests: dict[str, list[str]] = Field(default_factory=dict)
    untested: list[str] = Field(default_factory=list)
    untagged: list[str] = Field(default_factory=list)
    unknown: dict[str, list[str]] = Field(default_factory=dict)
    ungrounded_names: dict[str, list[str]] = Field(default_factory=dict)
    ungrounded_literals: dict[str, list[str]] = Field(default_factory=dict)

    @property
    def ok(self) -> bool:
        """Names and tags are hard requirements; literals are reported and repaired."""
        return not (self.untested or self.untagged or self.unknown or self.ungrounded_names)

    def feedback(self) -> str:
        parts = []
        if self.untested:
            parts.append("These clauses have no test named after them: " + ", ".join(self.untested))
        if self.untagged:
            parts.append(
                "These tests do not start with a clause id (test_cN_...): "
                + ", ".join(self.untagged)
            )
        for test, ids in self.unknown.items():
            parts.append(f"{test} names clauses the contract does not have: {', '.join(ids)}")
        for test, names in self.ungrounded_names.items():
            parts.append(
                f"{test} uses names the instruction never mentions: {', '.join(names)}. "
                "Use only the interface the contract defines."
            )
        for test, literals in self.ungrounded_literals.items():
            shown = "; ".join(repr(v) for v in literals[:4])
            parts.append(
                f"{test} asserts on text the contract does not state: {shown}. "
                "Assert only on what a clause or example states."
            )
        return "\n".join(parts)


def _squash(text: str) -> str:
    return " ".join(text.lower().split())


def clause_tags(source: str) -> dict[str, list[str]]:
    tags: dict[str, list[str]] = {}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef):
            match = CLAUSE_TEST.match(node.name)
            if match:
                tags[node.name] = [f"C{n}" for n in re.findall(r"c(\d+)_", match.group(1))]
    return tags


def _package_bindings(tree: ast.Module, package: str) -> tuple[set[str], dict[str, str]]:
    """Aliases bound to the package module, and names imported from it."""
    aliases: set[str] = set()
    imported: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == package or alias.name.startswith(package + "."):
                    aliases.add((alias.asname or alias.name).split(".")[0])
        elif _from_package(node, package):
            for alias in node.names:
                imported[alias.asname or alias.name] = alias.name
    return aliases, imported


def _dotted(node: ast.AST) -> list[str]:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return list(reversed(parts))
    return []


def _from_package(node: ast.AST, package: str) -> bool:
    return (
        isinstance(node, ast.ImportFrom)
        and bool(node.module)
        and (node.module == package or node.module.startswith(package + "."))
    )


def _names_used(
    func: ast.AST, aliases: set[str], imported: dict[str, str], package: str
) -> set[str]:
    """Package names a test touches: attribute paths, imports and call keywords."""
    names: set[str] = set()
    for node in ast.walk(func):
        if _from_package(node, package):
            names.update(alias.name for alias in node.names)
        if isinstance(node, ast.Attribute):
            path = _dotted(node)
            if path and path[0] in aliases:
                names.update(path[1:])
        if isinstance(node, ast.Call):
            path = _dotted(node.func)
            on_package = bool(path) and (path[0] in aliases or path[0] in imported)
            if on_package:
                names.update(k.arg for k in node.keywords if k.arg)
    return names


def _asserted_literals(func: ast.AST) -> tuple[list[str], set[str]]:
    """String literals inside asserts or `match=`, and every other literal in the test."""
    asserted: list[str] = []
    inside: set[int] = set()
    for node in ast.walk(func):
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assert):
            targets.append(node.test)
        if isinstance(node, ast.Call):
            targets.extend(k.value for k in node.keywords if k.arg == "match")
        for target in targets:
            for sub in ast.walk(target):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    inside.add(id(sub))
                    asserted.append(sub.value)
    others = {
        node.value
        for node in ast.walk(func)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in inside
    }
    return asserted, others


def _fragments(value: str, others: set[str]) -> list[str]:
    """Pieces of an asserted string once quoted names and the test's own inputs are cut out.

    "Invalid value for '--share'" becomes ["invalid value for"]: the option name is the
    test's own choice, the rest is the library's existing message.
    """
    cut = re.sub(r"'[^'\n]*'|\"[^\"\n]*\"", "\x00", value)
    for other in sorted(others, key=len, reverse=True):
        if len(other.strip()) >= 2:
            cut = cut.replace(other, "\x00")
    return [_squash(piece) for line in cut.splitlines() for piece in line.split("\x00")]


def _grounded_literal(value: str, instruction: str, corpus: Corpus, others: set[str]) -> bool:
    text = _squash(value)
    if text in instruction or text in corpus.text:
        return True
    pieces = [p for p in _fragments(value, others) if len(p) >= 4 and re.search(r"[a-z]", p)]
    return all(p in instruction or p in corpus.text for p in pieces)


def trace(contract: Contract, instruction: str, feature_source: str, corpus: Corpus) -> TraceReport:
    report = TraceReport()
    try:
        tree = ast.parse(feature_source)
    except SyntaxError:
        report.untested = [c.id for c in contract.clauses]
        return report

    known = {c.id for c in contract.clauses}
    report.clause_tests = {c.id: [] for c in contract.clauses}
    instruction_words = set(_WORD.findall(instruction))
    instruction_text = _squash(instruction)
    aliases, imported = _package_bindings(tree, corpus.package)
    aliases = aliases or {corpus.package}

    top_level = {
        alias.name
        for node in tree.body
        if _from_package(node, corpus.package)
        for alias in node.names
    }
    module_new = sorted(
        n for n in top_level if n not in corpus.identifiers and n not in instruction_words
    )
    if module_new:
        report.ungrounded_names["<module>"] = module_new

    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith("test"):
            continue
        match = CLAUSE_TEST.match(node.name)
        if not match:
            report.untagged.append(node.name)
        else:
            ids = [f"C{n}" for n in re.findall(r"c(\d+)_", match.group(1))]
            for clause in ids:
                if clause in known:
                    report.clause_tests[clause].append(node.name)
            missing = [c for c in ids if c not in known]
            if missing:
                report.unknown[node.name] = missing

        used = _names_used(node, aliases, imported, corpus.package)
        new = sorted(n for n in used if n not in corpus.identifiers and n not in instruction_words)
        if new:
            report.ungrounded_names[node.name] = new

        asserted, others = _asserted_literals(node)
        loose = [
            value
            for value in dict.fromkeys(asserted)
            if not _grounded_literal(value, instruction_text, corpus, others)
        ]
        if loose:
            report.ungrounded_literals[node.name] = loose

    report.untested = [c for c, tests in report.clause_tests.items() if not tests]
    return report
