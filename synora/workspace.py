"""A scratch git checkout of the base tree, for turning edits into a patch."""

from __future__ import annotations

import difflib
import re
import shutil
import subprocess
from pathlib import Path

from synora.authoring.authors import Edit

_GIT_ENV = {
    "GIT_AUTHOR_NAME": "synora",
    "GIT_AUTHOR_EMAIL": "synora@localhost",
    "GIT_COMMITTER_NAME": "synora",
    "GIT_COMMITTER_EMAIL": "synora@localhost",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}


class Workspace:
    def __init__(self, source: Path, folder: Path):
        self.folder = folder
        if folder.exists():
            shutil.rmtree(folder)
        shutil.copytree(source, folder, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        self._git("init", "-q")
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "base")

    def _git(self, *args: str) -> str:
        import os

        proc = subprocess.run(
            ["git", "-c", "core.autocrlf=false", *args],
            cwd=self.folder,
            capture_output=True,
            text=True,
            env={**os.environ, **_GIT_ENV},
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr}")
        return proc.stdout

    def reset(self) -> None:
        self._git("reset", "-q", "--hard")
        self._git("clean", "-qfd")

    def apply(self, edits: list[Edit]) -> list[str]:
        """Apply search-and-replace edits. Returns a list of problems; empty means applied."""
        problems: list[str] = []
        for number, edit in enumerate(edits, start=1):
            path = (self.folder / edit.file).resolve()
            if not path.is_relative_to(self.folder.resolve()) or "/tests/" in f"/{edit.file}":
                problems.append(f"edit {number}: {edit.file} is outside the library source")
                continue
            if not edit.search:
                if path.exists():
                    problems.append(f"edit {number}: {edit.file} already exists; use search text")
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(edit.replace, encoding="utf-8", newline="\n")
                continue
            if not path.exists():
                problems.append(f"edit {number}: {edit.file} does not exist")
                continue
            text = path.read_text(encoding="utf-8")
            updated, problem = replace_once(text, edit.search, edit.replace)
            if problem:
                problems.append(f"edit {number}: search text {problem} in {edit.file}")
                continue
            path.write_text(updated, encoding="utf-8", newline="\n")
        return problems

    def diff(self) -> str:
        self._git("add", "-A")
        return self._git("diff", "--cached", "--no-color", "--no-ext-diff")

    def changed_files(self) -> list[str]:
        self._git("add", "-A")
        return [line for line in self._git("diff", "--cached", "--name-only").splitlines() if line]


def replace_once(text: str, search: str, replace: str) -> tuple[str, str]:
    """Replace the one span of `text` that `search` names. Returns (text, problem).

    An exact match is used when there is exactly one. Otherwise the search is matched
    line by line with trailing whitespace and surrounding blank lines ignored, which
    absorbs the usual copy drift without ever guessing between two candidate spans.
    """
    hits = text.count(search)
    if hits == 1:
        return text.replace(search, replace, 1), ""
    if hits > 1:
        lines = [text[: m.start()].count("\n") + 1 for m in re.finditer(re.escape(search), text)]
        where = ", ".join(str(n) for n in lines[:6])
        return text, f"matches {hits} times (lines {where}); include more surrounding lines"

    wanted = [line.rstrip() for line in search.strip("\n").splitlines()]
    if not wanted:
        return text, "is empty"
    lines = text.splitlines(keepends=True)
    stripped = [line.rstrip() for line in lines]
    size = len(wanted)
    starts = [i for i in range(len(lines) - size + 1) if stripped[i : i + size] == wanted]
    if len(starts) == 1:
        start = starts[0]
        tail = "\n" if lines[start + size - 1].endswith("\n") else ""
        body = replace.strip("\n") + tail if replace.strip("\n") else ""
        return "".join([*lines[:start], body, *lines[start + size :]]), ""
    if len(starts) > 1:
        return text, f"matches {len(starts)} times; include more surrounding lines"
    closest = difflib.get_close_matches(wanted[0], [s for s in stripped if s.strip()], n=1)
    hint = f"; the closest line in the file is {closest[0].strip()!r}" if closest else ""
    return text, f"matches 0 times{hint}"
