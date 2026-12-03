"""Choose the shipped tasks: the strongest set that is also the most varied.

Each accepted task gets a fingerprint of what it actually touches, not what it is
called: its behaviour axis, the library symbols its patch lands in, the existing
tests that already exercise those symbols, and the vocabulary of its clauses.
Two tasks that rename the same idea end up close; tasks that change different
rules in different parts of the library end up far apart.

Selection is greedy max-min: start from the highest-quality task, then keep adding
the task whose nearest already-chosen neighbour is farthest away.
"""

from __future__ import annotations

import re
from itertools import combinations

from pydantic import BaseModel, Field

from synora.cartography import Cartography
from synora.forge import CandidateResult

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")
_STOP = frozenset(
    re.findall(
        r"\w+",
        "a an and are as at be by for from if in into is it its must not of on or that "
        "the then this to when which with without",
    )
)
WEIGHTS = {"axis": 0.25, "symbols": 0.3, "tests": 0.25, "words": 0.2}


class Fingerprint(BaseModel):
    task: str
    axis: str
    symbols: list[str]
    tests: list[str]
    words: list[str]


class Portfolio(BaseModel):
    chosen: list[str]
    quality: dict[str, float]
    distance: dict[str, dict[str, float]]
    fingerprints: list[Fingerprint]
    min_distance: float
    order: list[dict] = Field(default_factory=list)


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


def fingerprint(result: CandidateResult, carto: Cartography) -> Fingerprint:
    bundle = result.bundle
    assert bundle is not None
    symbols = touched_symbols(bundle.patch, carto)
    by_name = {s.qualname: s for s in carto.symbols}
    tests = sorted({t for name in symbols for t in by_name[name].sample_tests})
    text = " ".join(c.text for c in bundle.contract.clauses).lower()
    words = sorted({w for w in re.findall(r"[a-z][a-z_]{2,}", text) if w not in _STOP})
    return Fingerprint(
        task=result.slug, axis=result.axis, symbols=symbols, tests=tests, words=words
    )


def _jaccard_distance(a: list[str], b: list[str]) -> float:
    left, right = set(a), set(b)
    if not left and not right:
        return 0.0
    return 1.0 - len(left & right) / len(left | right)


def distance(a: Fingerprint, b: Fingerprint) -> float:
    parts = {
        "axis": 0.0 if a.axis == b.axis else 1.0,
        "symbols": _jaccard_distance(a.symbols, b.symbols),
        "tests": _jaccard_distance(a.tests, b.tests),
        "words": _jaccard_distance(a.words, b.words),
    }
    return round(sum(WEIGHTS[k] * v for k, v in parts.items()), 4)


def quality(result: CandidateResult) -> float:
    """Test strength first, then how cleanly the task came together."""
    metrics = result.bundle.metrics if result.bundle else {}
    decoys = metrics.get("decoys", 0) or 0
    aligned = (metrics.get("decoys_caught_by_own_clause", 0) / decoys) if decoys else 0.0
    rounds = metrics.get("repair_rounds", 1)
    score = (
        0.4 * float(metrics.get("mutation_score", 0.0))
        + 0.2 * float(metrics.get("patch_coverage", 0.0))
        + 0.25 * aligned
        + 0.15 * max(0.0, 1.0 - (rounds - 1) / 4)
    )
    return round(score, 4)


def select(results: list[CandidateResult], carto: Cartography, count: int = 5) -> Portfolio:
    accepted = [r for r in results if r.status == "accepted" and r.bundle is not None]
    prints = {r.slug: fingerprint(r, carto) for r in accepted}
    scores = {r.slug: quality(r) for r in accepted}
    matrix: dict[str, dict[str, float]] = {s: {s: 0.0} for s in prints}
    for a, b in combinations(sorted(prints), 2):
        matrix[a][b] = matrix[b][a] = distance(prints[a], prints[b])

    remaining = sorted(prints, key=lambda s: (-scores[s], s))
    chosen: list[str] = []
    order: list[dict] = []
    while remaining and len(chosen) < count:
        if not chosen:
            pick = remaining[0]
            nearest = None
        else:
            pick = max(
                remaining,
                key=lambda s: (min(matrix[s][c] for c in chosen), scores[s], s),
            )
            nearest = min(chosen, key=lambda c: matrix[pick][c])
        order.append(
            {
                "task": pick,
                "quality": scores[pick],
                "nearest": nearest,
                "distance_to_nearest": matrix[pick][nearest] if nearest else None,
            }
        )
        chosen.append(pick)
        remaining.remove(pick)

    pairs = [matrix[a][b] for a, b in combinations(chosen, 2)]
    return Portfolio(
        chosen=chosen,
        quality=scores,
        distance=matrix,
        fingerprints=[prints[s] for s in sorted(prints)],
        min_distance=min(pairs) if pairs else 0.0,
        order=order,
    )
