"""Text clean-up: stable test output for feedback, tidy examples for instructions.

Feedback sent to a model must be identical between a live run and its replay,
so timings, memory addresses and temporary paths are replaced first.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize

_RULES = [
    (re.compile(r"\bin \d+(\.\d+)?s\b"), "in <time>"),
    (re.compile(r"\(\d+:\d{2}:\d{2}\)"), "(<time>)"),
    (re.compile(r"0x[0-9a-fA-F]{6,16}"), "0x<addr>"),
    # pytest shortens long reprs to their last characters: "<click.shell...7fdc07e449c0>"
    (re.compile(r"\.\.\.[0-9a-fA-F]{4,16}>"), "...<addr>>"),
    (re.compile(r"/tmp/[\w./-]+"), "<tmp>"),
    (re.compile(r"pytest-of-\w+/pytest-\d+"), "<pytest-tmp>"),
]


def normalize(text: str) -> str:
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text


# The count line `pytest -q` prints last: "1 failed, 2445 passed, 24 skipped in 3.10s".
_PYTEST_TOTALS = re.compile(
    r"^\d+ (failed|passed|errors?|skipped|deselected|xfailed|xpassed)\b.*$\n?", re.MULTILINE
)


def strip_totals(text: str) -> str:
    """Drop pytest count lines, which track the whole suite rather than one test."""
    return _PYTEST_TOTALS.sub("", text)


def failure_block(log: str, test_id: str, limit: int = 3500) -> str:
    """The traceback section pytest printed for one failing test.

    The section ends at the next section header, or at the closing count line when it
    is the last one, so the excerpt does not depend on which other tests failed.
    """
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
        line = lines[index]
        if (line.startswith(("____", "====")) or _PYTEST_TOTALS.match(line)) and index > start + 1:
            end = index
            break
    return normalize("\n".join(lines[start:end]))[:limit]


def collection_summary(errors: dict[str, str], limit: int = 3000) -> str:
    return normalize("\n\n".join(f"{k}:\n{v}" for k, v in sorted(errors.items())))[:limit]


_PY_BLOCK = re.compile(r"(```python\n)(.*?)(```)", re.DOTALL)


# C0 and C1 control characters other than tab and newlines. A model sometimes emits
# them where it meant punctuation (an inverted question mark came out as three).
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def strip_controls(text: str) -> str:
    """Drop control characters that no reader can see and no font can draw."""
    return _CONTROL.sub("", text)


def tidy_python_examples(markdown: str) -> str:
    """Give every ```python example one statement per line when that makes it parse.

    Authors sometimes squeeze an example onto one line with semicolons, which is not
    valid Python once a decorator or a `def` is involved. Splitting on the semicolons
    the tokenizer sees (never inside strings) fixes that; a block that parses already,
    or still does not parse after splitting, is left exactly as written.
    """

    def fix(match: re.Match[str]) -> str:
        code = match.group(2)
        if _parses(code):
            return match.group(0)
        split = _split_statements(code)
        if split is None or not _parses(split):
            return match.group(0)
        return match.group(1) + split + match.group(3)

    return _PY_BLOCK.sub(fix, markdown)


def _parses(code: str) -> bool:
    try:
        ast.parse(code)
    except SyntaxError:
        return False
    return True


def _split_statements(code: str) -> str | None:
    lines = code.splitlines(keepends=True)
    cuts: dict[int, list[int]] = {}
    try:
        for token in tokenize.generate_tokens(io.StringIO(code).readline):
            if token.type == tokenize.OP and token.string == ";":
                cuts.setdefault(token.start[0] - 1, []).append(token.start[1])
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return None
    out: list[str] = []
    for number, line in enumerate(lines):
        if number not in cuts:
            out.append(line.rstrip("\n"))
            continue
        indent = line[: len(line) - len(line.lstrip())]
        start = 0
        for column in [*cuts[number], len(line)]:
            piece = line[start:column].strip()
            if piece:
                out.append(indent + piece)
            start = column + 1
    return "\n".join(out) + "\n"
