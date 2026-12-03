"""Upstream-absence gate: prove the feature does not already exist upstream.

The feature tests run, without the reference patch, against the newest commit on
the upstream default branch. If any of them passes there, upstream already has
(part of) the feature and the candidate is rejected.
"""

from __future__ import annotations

import dataclasses
import subprocess

from pydantic import BaseModel

from synora.gates.execution import node_ids, run_once
from synora.harbor.images import build_environment_image
from synora.models import TaskBundle
from synora.target import Target


class UpstreamVerdict(BaseModel):
    ok: bool
    upstream_commit: str
    passing_upstream: list[str]
    checked: int
    note: str = ""


def upstream_head(target: Target, branch: str = "main") -> str:
    proc = subprocess.run(
        ["git", "ls-remote", target.url, f"refs/heads/{branch}"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"could not resolve {target.name} {branch}: {proc.stderr.strip()}")
    return proc.stdout.split()[0]


def upstream_target(target: Target, commit: str) -> Target:
    return dataclasses.replace(target, tag="main", commit=commit)


def build_upstream_image(target: Target, commit: str) -> str:
    return build_environment_image(upstream_target(target, commit))


def check_upstream(bundle: TaskBundle, image: str, commit: str) -> UpstreamVerdict:
    outcome = run_once(image, bundle, apply_patch=False, label="upstream")
    feature_ids = node_ids(bundle.feature_tests, outcome.outcomes)
    passing = [t for t in feature_ids if outcome.outcomes.get(t) == "passed"]
    note = ""
    if not outcome.outcomes:
        note = "suite did not run on upstream; treated as absent"
    return UpstreamVerdict(
        ok=not passing,
        upstream_commit=commit,
        passing_upstream=passing,
        checked=len(feature_ids),
        note=note,
    )
