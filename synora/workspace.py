"""A scratch git checkout of the base tree, for turning edits into a patch."""

from __future__ import annotations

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
                path.write_text(edit.replace, encoding="utf-8")
                continue
            if not path.exists():
                problems.append(f"edit {number}: {edit.file} does not exist")
                continue
            text = path.read_text(encoding="utf-8")
            hits = text.count(edit.search)
            if hits != 1:
                problems.append(
                    f"edit {number}: search text matches {hits} times in {edit.file}; "
                    "it must match exactly once"
                )
                continue
            path.write_text(text.replace(edit.search, edit.replace, 1), encoding="utf-8")
        return problems

    def diff(self) -> str:
        self._git("add", "-A")
        return self._git("diff", "--cached", "--no-color", "--no-ext-diff")

    def changed_files(self) -> list[str]:
        self._git("add", "-A")
        return [line for line in self._git("diff", "--cached", "--name-only").splitlines() if line]
