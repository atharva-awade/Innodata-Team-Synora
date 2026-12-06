"""Stage 2: map the repository before proposing anything.

Static pass: every class, function and method in the package, with its span,
signature and docstring, plus the extension seams (base classes that the
package itself subclasses, the hooks those subclasses override, and the
constructor knobs of the core objects).

Dynamic pass: the whole suite runs under coverage with per-test contexts in
the lab image, so each symbol knows how many tests execute it and which ones.
"""

from __future__ import annotations

import ast
import json
import re
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from synora import docker
from synora.lab import build_lab_image
from synora.paths import EVIDENCE
from synora.source import export_source
from synora.target import Target

SAMPLE_TESTS = 6

_COVERAGE_SCRIPT = """
set -e
cd /app
cat > /tmp/covrc <<'RC'
[run]
dynamic_context = test_function
source = click
data_file = /tmp/.coverage
RC
python -m coverage run --rcfile=/tmp/covrc -m pytest -q -p no:cacheprovider tests \
  > /out/pytest.log 2>&1 || true
python -m coverage json --rcfile=/tmp/covrc --show-contexts -o /out/coverage.json > /dev/null
"""


class Symbol(BaseModel):
    qualname: str
    kind: Literal["class", "function", "method"]
    module: str
    file: str
    start: int
    end: int
    public: bool
    doc: str = ""
    signature: str = ""
    bases: list[str] = Field(default_factory=list)
    tests: int = 0
    sample_tests: list[str] = Field(default_factory=list)


class Seam(BaseModel):
    name: str
    kind: Literal["base-class", "hook", "constructor"]
    symbol: str
    detail: str


class Cartography(BaseModel):
    target: str
    commit: str
    modules: list[str]
    exports: list[str]
    symbols: list[Symbol]
    seams: list[Seam]
    covered_tests: int

    def symbol(self, qualname: str) -> Symbol | None:
        return next((s for s in self.symbols if s.qualname == qualname), None)

    def in_module(self, module: str) -> list[Symbol]:
        return [s for s in self.symbols if s.module == module]


def _first_line(node: ast.AST) -> str:
    doc = ast.get_docstring(node) if isinstance(node, (ast.ClassDef, ast.FunctionDef)) else None
    return (doc or "").strip().splitlines()[0] if doc else ""


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    return f"({ast.unparse(node.args)})"


def _is_public(name: str) -> bool:
    return not name.startswith("_") or (name.startswith("__") and name.endswith("__"))


def static_symbols(package_dir: Path, package: str) -> tuple[list[str], list[Symbol]]:
    modules: list[str] = []
    symbols: list[Symbol] = []
    root = package_dir.parent
    for path in sorted(package_dir.glob("*.py")):
        module = f"{package}.{path.stem}" if path.stem != "__init__" else package
        modules.append(module)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(root.parent).as_posix()
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                symbols.append(
                    Symbol(
                        qualname=f"{module}.{node.name}",
                        kind="class",
                        module=module,
                        file=rel,
                        start=node.lineno,
                        end=node.end_lineno or node.lineno,
                        public=_is_public(node.name) and not path.stem.startswith("_"),
                        doc=_first_line(node),
                        bases=[ast.unparse(b) for b in node.bases],
                    )
                )
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        symbols.append(
                            Symbol(
                                qualname=f"{module}.{node.name}.{item.name}",
                                kind="method",
                                module=module,
                                file=rel,
                                start=item.lineno,
                                end=item.end_lineno or item.lineno,
                                public=_is_public(node.name) and _is_public(item.name),
                                doc=_first_line(item),
                                signature=_signature(item),
                            )
                        )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.append(
                    Symbol(
                        qualname=f"{module}.{node.name}",
                        kind="function",
                        module=module,
                        file=rel,
                        start=node.lineno,
                        end=node.end_lineno or node.lineno,
                        public=_is_public(node.name) and not path.stem.startswith("_"),
                        doc=_first_line(node),
                        signature=_signature(node),
                    )
                )
    return modules, symbols


def package_exports(package_dir: Path) -> list[str]:
    tree = ast.parse((package_dir / "__init__.py").read_text(encoding="utf-8"))
    names = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            names.extend(alias.asname or alias.name for alias in node.names)
    return sorted(set(names))


def find_seams(symbols: list[Symbol], exports: list[str]) -> list[Seam]:
    classes = {s.qualname.rsplit(".", 1)[-1]: s for s in symbols if s.kind == "class"}
    methods: dict[str, set[str]] = defaultdict(set)
    for s in symbols:
        if s.kind == "method":
            owner, name = s.qualname.rsplit(".", 1)
            methods[owner.rsplit(".", 1)[-1]].add(name)

    children: dict[str, list[str]] = defaultdict(list)
    for name, cls in classes.items():
        for base in cls.bases:
            base_name = base.split("[", 1)[0].rsplit(".", 1)[-1]
            if base_name in classes:
                children[base_name].append(name)

    seams: list[Seam] = []
    for base, subs in sorted(children.items()):
        if len(subs) < 2 or base not in exports:
            continue
        cls = classes[base]
        seams.append(
            Seam(
                name=base,
                kind="base-class",
                symbol=cls.qualname,
                detail=f"subclassed by {', '.join(sorted(subs))}",
            )
        )
        overridden = sorted(
            {m for sub in subs for m in methods.get(sub, set())}
            & methods.get(base, set()) - {"__init__", "__repr__"}
        )
        for hook in overridden:
            who = sorted(sub for sub in subs if hook in methods.get(sub, set()))
            seams.append(
                Seam(
                    name=f"{base}.{hook}",
                    kind="hook",
                    symbol=f"{cls.qualname}.{hook}",
                    detail=f"overridden by {', '.join(who)}",
                )
            )

    for name in ("Context", "Command", "Group", "Option", "Argument", "Parameter"):
        init = next(
            (s for s in symbols if s.qualname.endswith(f".{name}.__init__")),
            None,
        )
        if init:
            seams.append(
                Seam(
                    name=f"{name}()",
                    kind="constructor",
                    symbol=init.qualname,
                    detail=init.signature,
                )
            )
    return seams


def run_coverage(target: Target) -> dict:
    image = build_lab_image(target)
    with tempfile.TemporaryDirectory(prefix="synora-cov-") as tmp:
        out = Path(tmp)
        out.chmod(0o777)
        docker.run(
            image,
            ["bash", "-c", _COVERAGE_SCRIPT],
            mounts=(docker.Mount(out, "/out", read_only=False),),
            user="root",
            timeout=1800,
        )
        report = out / "coverage.json"
        if not report.exists():
            log = (
                (out / "pytest.log").read_text(errors="replace")
                if (out / "pytest.log").exists()
                else ""
            )
            raise docker.DockerError(f"coverage run produced no report:\n{log[-3000:]}")
        return json.loads(report.read_text(encoding="utf-8"))


def attach_tests(symbols: list[Symbol], coverage: dict, root_prefix: str = "/app/") -> int:
    by_file: dict[str, dict[int, set[str]]] = {}
    every: set[str] = set()
    for path, data in coverage.get("files", {}).items():
        rel = path.removeprefix(root_prefix)
        lines: dict[int, set[str]] = {}
        for line, contexts in (data.get("contexts") or {}).items():
            tests = {c for c in contexts if c}
            if tests:
                lines[int(line)] = tests
                every |= tests
        by_file[rel] = lines

    for symbol in symbols:
        lines = by_file.get(symbol.file, {})
        hit: set[str] = set()
        for line in range(symbol.start, symbol.end + 1):
            hit |= lines.get(line, set())
        symbol.tests = len(hit)
        symbol.sample_tests = sorted(hit)[:SAMPLE_TESTS]
    return len(every)


def map_repository(target: Target, with_coverage: bool = True) -> Cartography:
    source = export_source(target)
    package_dir = source / target.source_dir / target.package
    modules, symbols = static_symbols(package_dir, target.package)
    exports = package_exports(package_dir)
    covered = 0
    if with_coverage:
        covered = attach_tests(symbols, run_coverage(target))
    carto = Cartography(
        target=target.name,
        commit=target.commit,
        modules=modules,
        exports=exports,
        symbols=symbols,
        seams=find_seams(symbols, exports),
        covered_tests=covered,
    )
    path = cartography_path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(carto.model_dump_json(indent=1), encoding="utf-8")
    return carto


def cartography_path(target: Target) -> Path:
    return EVIDENCE / "cartography" / f"{target.slug}-{target.short_commit}.json"


def load_cartography(target: Target) -> Cartography:
    return Cartography.model_validate_json(cartography_path(target).read_text(encoding="utf-8"))


_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")


def touched_symbols(patch: str, carto: Cartography) -> list[str]:
    """Base-tree symbols whose line span overlaps a hunk of the patch."""
    spans: list[tuple[str, int, int]] = []
    current = None
    for line in patch.splitlines():
        if line.startswith("--- "):
            path = line[4:].strip()
            current = path[2:] if path.startswith("a/") else None
        hunk = _HUNK.match(line)
        if hunk and current:
            start, count = int(hunk.group(1)), int(hunk.group(2) or 1)
            spans.append((current, start, start + max(count, 1) - 1))
    found = {
        symbol.qualname
        for symbol in carto.symbols
        for file, start, end in spans
        if symbol.file == file and symbol.start <= end and symbol.end >= start
    }
    # Keep the innermost names: a method implies its class.
    return sorted(n for n in found if not any(o != n and o.startswith(n + ".") for o in found))
