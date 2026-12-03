"""Maintainer review: would the project accept this task as a real feature request?

The gates prove that a task is valid and that its tests catch broken implementations.
They cannot tell whether the instruction's premise is true (does the library really
lack this today?), whether the change quietly alters what existing users get by
default, or whether the reference design is one a maintainer would merge. A separate
reviewer answers those three questions from the instruction, the current source of
the code the patch touches, and the patch. It never sees the tests.

New runs use the review as a gate inside the factory loop (see `forge.py`). This
module reviews the accepted tasks of a finished run after the fact. Rulings go
through the run's cassette like every other model call, so a replay reproduces them
offline, and `select` places flagged tasks only after every clean one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from synora.authoring.authors import Authors, Review
from synora.authoring.context import RepoView
from synora.cartography import load_cartography
from synora.forge import RunManifest, load_results
from synora.ledger import Ledger
from synora.llm import Cassette, ModelClient
from synora.paths import RUNS
from synora.source import export_source
from synora.target import CLICK, Target


class ReviewRecord(BaseModel):
    task: str
    run_id: str
    review: Review | None = None
    error: str = ""


def review_run(run_id: str, mode: Literal["live", "replay"], target: Target = CLICK) -> Path:
    """Review every accepted task of a run; write runs/<run>/reviews.json."""
    run_dir = RUNS / run_id
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    ledger = Ledger(run_dir / "ledger.jsonl")
    client = ModelClient(Cassette(run_dir / "cassette", mode), ledger)
    view = RepoView(export_source(target), target, load_cartography(target))
    authors = Authors(client, manifest.models, view, manifest.thinking)

    records: list[ReviewRecord] = []
    for result in load_results(run_dir):
        if result.status != "accepted" or result.bundle is None:
            continue
        bundle = result.bundle
        try:
            review = authors.review(bundle.contract, bundle.instruction, bundle.patch)
        except Exception as exc:  # a missing review must not stop the others
            records.append(ReviewRecord(task=result.slug, run_id=run_id, error=str(exc)[:300]))
            continue
        records.append(ReviewRecord(task=result.slug, run_id=run_id, review=review))
        if mode == "live":
            ledger.event(
                "review",
                "ruled",
                task=result.slug,
                flags=review.flags,
                realism=review.realism,
                notes=review.notes[:300],
            )

    out = run_dir / "reviews.json"
    out.write_text(
        json.dumps([r.model_dump() for r in records], indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out


def load_reviews(run_dir: Path) -> dict[str, ReviewRecord]:
    path = run_dir / "reviews.json"
    if not path.exists():
        return {}
    return {
        record["task"]: ReviewRecord.model_validate(record)
        for record in json.loads(path.read_text(encoding="utf-8"))
    }
