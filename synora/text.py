"""Turn noisy test output into stable text.

Feedback sent to a model must be identical between a live run and its replay,
so timings, memory addresses and temporary paths are replaced first.
"""

from __future__ import annotations

import re

_RULES = [
    (re.compile(r"\bin \d+(\.\d+)?s\b"), "in <time>"),
    (re.compile(r"\(\d+:\d{2}:\d{2}\)"), "(<time>)"),
    (re.compile(r"0x[0-9a-fA-F]{6,16}"), "0x<addr>"),
    (re.compile(r"/tmp/[\w./-]+"), "<tmp>"),
    (re.compile(r"pytest-of-\w+/pytest-\d+"), "<pytest-tmp>"),
]


def normalize(text: str) -> str:
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text


def failure_block(log: str, test_id: str, limit: int = 3500) -> str:
    """The traceback section pytest printed for one failing test."""
    name = test_id.split("::", 1)[-1]
    lines = log.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.startswith("_") and f" {name} " in line:
            start = index
            break
    if start is None:
        hits = [line for line in lines if name in line]
        return normalize("\n".join(hits[:10]))[:limit]
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith(("____", "====")) and index > start + 1:
            end = index
            break
    return normalize("\n".join(lines[start:end]))[:limit]


def collection_summary(errors: dict[str, str], limit: int = 3000) -> str:
    return normalize("\n\n".join(f"{k}:\n{v}" for k, v in sorted(errors.items())))[:limit]
