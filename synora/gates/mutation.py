"""Mutants of the reference patch, and only of the patch.

Each mutant changes one node on a line the patch added. The rest of the file is
left byte for byte, so a mutant's diff against the reference is one small hunk
that a person (or the triage step) can read at a glance.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

_ROR = {
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}
_AOR = {
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
    ast.Mult: ast.Div,
    ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mult,
    ast.Mod: ast.FloorDiv,
}
_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@dataclass(frozen=True)
class Mutant:
    id: str
    file: str
    line: int
    operator: str
    original: str
    mutated: str
    source: str


def added_lines(patch: str, prefix: str = "src/") -> dict[str, set[int]]:
    """Line numbers, in the patched file, of every line the patch adds under `prefix`."""
    lines: dict[str, set[int]] = {}
    current: str | None = None
    number = 0
    for raw in patch.splitlines():
        if raw.startswith("+++ "):
            path = raw[4:].strip()
            path = path[2:] if path.startswith("b/") else path
            current = path if path.startswith(prefix) and path.endswith(".py") else None
            continue
        if raw.startswith("--- "):
            continue
        hunk = _HUNK.match(raw)
        if hunk:
            number = int(hunk.group(1))
            continue
        if current is None or raw.startswith("\\"):
            continue
        if raw.startswith("+"):
            lines.setdefault(current, set()).add(number)
            number += 1
        elif raw.startswith(" ") or raw == "":
            number += 1
    return lines


def _offsets(source: str) -> list[int]:
    starts, total = [], 0
    for line in source.splitlines(keepends=True):
        starts.append(total)
        total += len(line)
    return starts


def _span(node: ast.AST, starts: list[int], source: str) -> tuple[int, int]:
    def at(line: int, col: int) -> int:
        # col_offset counts UTF-8 bytes; convert within the line.
        text = source[starts[line - 1] :]
        return starts[line - 1] + len(text.encode("utf-8")[:col].decode("utf-8", "ignore"))

    return at(node.lineno, node.col_offset), at(node.end_lineno, node.end_col_offset)


def _skipped_scopes(tree: ast.AST) -> set[int]:
    """Line numbers inside overloads, TYPE_CHECKING blocks and docstrings."""
    skip: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names = {ast.unparse(d).rsplit(".", 1)[-1] for d in node.decorator_list}
            if "overload" in names:
                skip.update(range(node.lineno, node.end_lineno + 1))
        if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            skip.update(range(node.lineno, node.end_lineno + 1))
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr):
            value = body[0].value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                skip.update(range(body[0].lineno, body[0].end_lineno + 1))
    return skip


def _annotation_nodes(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        annotations = []
        if isinstance(node, ast.arg) and node.annotation:
            annotations.append(node.annotation)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
            annotations.append(node.returns)
        if isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
        for annotation in annotations:
            ids.update(id(sub) for sub in ast.walk(annotation))
    return ids


def _replacements(node: ast.AST) -> list[tuple[str, str]]:
    """(operator, replacement source) pairs for one node."""
    out: list[tuple[str, str]] = []
    if isinstance(node, ast.Compare):
        for index, op in enumerate(node.ops):
            swap = _ROR.get(type(op))
            if swap:
                ops = list(node.ops)
                ops[index] = swap()
                clone = ast.Compare(left=node.left, ops=ops, comparators=node.comparators)
                out.append(("relational", f"({ast.unparse(clone)})"))
    elif isinstance(node, ast.BoolOp):
        flipped = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        out.append(("logical", f"({ast.unparse(ast.BoolOp(op=flipped, values=node.values))})"))
    elif isinstance(node, ast.BinOp) and type(node.op) in _AOR:
        swapped = _AOR[type(node.op)]()
        clone = ast.BinOp(left=node.left, op=swapped, right=node.right)
        out.append(("arithmetic", f"({ast.unparse(clone)})"))
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        out.append(("negation-removed", f"({ast.unparse(node.operand)})"))
    elif isinstance(node, ast.Constant) and type(node.value) in (bool, int, float):
        value = node.value
        if isinstance(value, bool):
            new = repr(not value)
        elif value in (0, 1):
            new = repr(type(value)(1 - value))
        else:
            new = repr(value + 1)
        out.append(("constant", new))
    elif isinstance(node, ast.Return) and node.value is not None:
        is_none = isinstance(node.value, ast.Constant) and node.value.value is None
        if not is_none:
            out.append(("return-value", "return None"))
    if isinstance(node, (ast.Expr, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Raise)):
        is_doc = isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        if not is_doc and not (isinstance(node, ast.AnnAssign) and node.value is None):
            out.append(("statement-deleted", "pass"))
    return out


def _conditions(tree: ast.AST) -> set[int]:
    return {
        id(node.test) for node in ast.walk(tree) if isinstance(node, (ast.If, ast.While, ast.IfExp))
    }


def mutants_for(file: str, source: str, lines: set[int]) -> list[Mutant]:
    tree = ast.parse(source)
    starts = _offsets(source)
    skip = _skipped_scopes(tree)
    in_annotation = _annotation_nodes(tree)
    conditions = _conditions(tree)
    seen: set[str] = set()
    found: list[Mutant] = []

    for node in ast.walk(tree):
        if not hasattr(node, "lineno") or node.lineno not in lines or node.lineno in skip:
            continue
        if id(node) in in_annotation:
            continue
        options = _replacements(node)
        negated = isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not)
        if id(node) in conditions and not negated:
            options.append(("condition-negated", f"(not {ast.unparse(node)})"))
        for operator, replacement in options:
            begin, end = _span(node, starts, source)
            original = source[begin:end]
            mutated = source[:begin] + replacement + source[end:]
            if mutated == source or mutated in seen:
                continue
            try:
                compile(mutated, file, "exec")
            except SyntaxError:
                continue
            seen.add(mutated)
            found.append(
                Mutant(
                    id="",
                    file=file,
                    line=node.lineno,
                    operator=operator,
                    original=" ".join(original.split())[:160],
                    mutated=" ".join(replacement.split())[:160],
                    source=mutated,
                )
            )

    found.sort(key=lambda m: (m.file, m.line, m.operator, m.mutated))
    return found


def generate(sources: dict[str, str], patch: str, limit: int = 120) -> list[Mutant]:
    """Mutants for every added line of every patched source file, numbered stably."""
    added = added_lines(patch)
    every: list[Mutant] = []
    for file in sorted(added):
        if file in sources:
            every.extend(mutants_for(file, sources[file], added[file]))
    if len(every) > limit:
        step = len(every) / limit
        every = [every[int(i * step)] for i in range(limit)]
    return [
        Mutant(
            id=f"m{index:03d}",
            file=m.file,
            line=m.line,
            operator=m.operator,
            original=m.original,
            mutated=m.mutated,
            source=m.source,
        )
        for index, m in enumerate(every, start=1)
    ]
