"""Filesystem layout shared by every stage."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).resolve().parent / "harbor" / "assets"
TEMPLATES = Path(__file__).resolve().parent / "harbor" / "templates"

TASKS = ROOT / "tasks"
EVIDENCE = ROOT / "evidence"
RUNS = ROOT / "runs"
CACHE = ROOT / ".synora-cache"
