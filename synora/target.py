"""The upstream repository every generated task starts from."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    name: str
    url: str
    tag: str
    commit: str
    license: str
    source_dir: str
    tests_dir: str
    python_image: str
    build_requirements: tuple[str, ...]
    test_requirements: tuple[str, ...]
    package: str
    axes: tuple[tuple[str, str, tuple[str, ...]], ...]

    @property
    def slug(self) -> str:
        return self.name.replace("/", "-")

    @property
    def short_commit(self) -> str:
        return self.commit[:7]


CLICK = Target(
    name="pallets/click",
    url="https://github.com/pallets/click.git",
    tag="8.5.1",
    commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
    license="BSD-3-Clause",
    source_dir="src",
    tests_dir="tests",
    python_image=(
        "python:3.12-bookworm"
        "@sha256:5f0cc9bc924d72614831d2b1575de5d7c4114609a0d42ca60dfc2f0abca10dd6"
    ),
    build_requirements=("flit_core==3.12.0",),
    test_requirements=(
        "pytest==9.0.2",
        "pluggy==1.6.0",
        "iniconfig==2.3.0",
        "packaging==26.0",
        "pygments==2.20.0",
    ),
    package="click",
    axes=(
        ("parsing-rules", "How arguments and options are parsed and related", ("parser", "core")),
        ("value-conversion", "How raw strings become typed values", ("types",)),
        ("help-output", "What help screens and usage lines show", ("formatting", "core")),
        ("context-defaults", "Where defaults, env vars and context state come from", ("core",)),
        ("shell-completion", "Completion candidates for each shell", ("shell_completion",)),
        ("testing-utilities", "What CliRunner and its results offer", ("testing",)),
        ("terminal-ui", "Prompts, progress bars, styling and pagers", ("termui", "_termui_impl")),
        (
            "errors-and-exit",
            "How failures are reported and exit codes chosen",
            ("exceptions", "core"),
        ),
    ),
)
