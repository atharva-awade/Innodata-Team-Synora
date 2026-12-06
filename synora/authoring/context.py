"""Code context handed to each author. Each author sees only what its role needs."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from synora.cartography import Cartography, Symbol, touched_symbols
from synora.target import Target


class RepoView:
    """Read-only view of the exported base-commit tree."""

    def __init__(self, root: Path, target: Target, carto: Cartography):
        self.root = root
        self.target = target
        self.carto = carto

    def module_path(self, module: str) -> Path:
        parts = module.split(".")
        package_dir = self.root / self.target.source_dir / parts[0]
        if len(parts) == 1:
            return package_dir / "__init__.py"
        return package_dir / f"{parts[1]}.py"

    def module_file(self, module: str) -> str:
        return self.module_path(module).relative_to(self.root).as_posix()

    def read(self, relative: str) -> str:
        return (self.root / relative).read_text(encoding="utf-8")

    def axis_modules(self, axis: str) -> list[str]:
        for name, _, modules in self.target.axes:
            if name == axis:
                return [f"{self.target.package}.{m}" for m in modules]
        raise KeyError(axis)

    def axis_description(self, axis: str) -> str:
        return next(desc for name, desc, _ in self.target.axes if name == axis)

    def outline(self, module: str, public_only: bool = True) -> str:
        """Signatures and first docstring lines of a module's classes and functions."""
        lines = [f"# {module} ({self.module_file(module)})"]
        for symbol in self.carto.in_module(module):
            if public_only and not symbol.public:
                continue
            lines.append(_outline_line(symbol))
        return "\n".join(lines)

    def changelog(self, max_chars: int = 9000) -> str:
        path = self.root / "CHANGES.md"
        return path.read_text(encoding="utf-8")[:max_chars] if path.exists() else ""

    def exports(self) -> str:
        return ", ".join(self.carto.exports)

    def seams_for(self, modules: list[str]) -> str:
        rows = [
            f"- [{seam.kind}] {seam.name}: {seam.detail[:160]}"
            for seam in self.carto.seams
            if any(seam.symbol.startswith(m + ".") for m in modules)
        ]
        return "\n".join(rows)

    def patch_context(self, patch: str, max_chars: int = 120_000) -> str:
        """Current source of every symbol a patch touches, innermost spans only."""
        by_name = {s.qualname: s for s in self.carto.symbols}
        spans: dict[str, list[tuple[int, int, str]]] = {}
        for name in touched_symbols(patch, self.carto):
            symbol = by_name[name]
            spans.setdefault(symbol.file, []).append((symbol.start, symbol.end, name))
        blocks = []
        for file, ranges in sorted(spans.items()):
            lines = self.read(file).splitlines()
            for start, end, name in sorted(ranges):
                body = "\n".join(lines[start - 1 : end])
                blocks.append(f"# {file}, {name} (lines {start}-{end})\n{body}")
        return "\n\n".join(blocks)[:max_chars]

    def files_for_symbols(self, qualnames: list[str]) -> list[str]:
        files: list[str] = []
        for name in qualnames:
            symbol = self.carto.symbol(name) or _closest(self.carto, name)
            if symbol and symbol.file not in files:
                files.append(symbol.file)
        return files

    def test_examples(self, modules: list[str], max_files: int = 2, max_chars: int = 14000) -> str:
        """Existing test modules that exercise the given modules most, for style."""
        counts: dict[str, int] = {}
        for symbol in self.carto.symbols:
            if symbol.module in modules:
                for test in symbol.sample_tests:
                    module = test.split(".", 1)[0]
                    counts[module] = counts.get(module, 0) + 1
        chosen = sorted(counts, key=lambda m: -counts[m])[:max_files]
        blocks = []
        budget = max_chars
        for module in chosen:
            path = self._test_file(module)
            if not path:
                continue
            text = path.read_text(encoding="utf-8")[: max(budget, 0)]
            budget -= len(text)
            blocks.append(f"# {path.relative_to(self.root).as_posix()}\n{text}")
        conftest = self.root / "tests" / "conftest.py"
        if conftest.exists():
            blocks.insert(0, f"# tests/conftest.py\n{conftest.read_text(encoding='utf-8')}")
        return "\n\n".join(blocks)

    def _test_file(self, module: str) -> Path | None:
        direct = self.root / "tests" / f"{module}.py"
        if direct.exists():
            return direct
        matches = sorted((self.root / "tests").rglob(f"{module}.py"))
        return matches[0] if matches else None


def _outline_line(symbol: Symbol) -> str:
    name = symbol.qualname.split(".", 2)[-1] if symbol.qualname.count(".") >= 2 else symbol.qualname
    head = {
        "class": f"class {name}({', '.join(symbol.bases)})",
        "function": f"def {name}{symbol.signature}",
        "method": f"    def {name.rsplit('.', 1)[-1]}{symbol.signature}",
    }[symbol.kind]
    head = re.sub(r"\s+", " ", head)
    if len(head) > 220:
        head = head[:217] + "..."
    return f"{head}  # {symbol.doc}" if symbol.doc else head


def _closest(carto: Cartography, name: str) -> Symbol | None:
    tail = name.rsplit(".", 1)[-1]
    return next((s for s in carto.symbols if s.qualname.endswith("." + tail)), None)


def public_names(source: str) -> set[str]:
    """Top-level public names defined in a Python source string."""
    names: set[str] = set()
    for node in ast.parse(source).body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and not node.name.startswith("_"):
            names.add(node.name)
    return names
