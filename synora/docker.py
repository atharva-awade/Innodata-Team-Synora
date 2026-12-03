"""Thin wrapper over the docker CLI. Every call is explicit about network and user."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


class DockerError(RuntimeError):
    pass


@dataclass(frozen=True)
class Mount:
    host: Path
    container: str
    read_only: bool = True

    def flag(self) -> str:
        spec = f"type=bind,source={self.host.resolve()},target={self.container}"
        return f"{spec},readonly" if self.read_only else spec


@dataclass(frozen=True)
class RunResult:
    returncode: int
    stdout: str
    stderr: str


def build(
    context: Path, tag: str, *, build_args: dict[str, str] | None = None, timeout: int = 1800
) -> str:
    """Build an image. Proxy build arguments imply host networking (the proxy is local)."""
    args = ["docker", "build", "-q", "-t", tag]
    if build_args:
        args += ["--network", "host"]
        for name, value in build_args.items():
            args += ["--build-arg", f"{name}={value}"]
    proc = subprocess.run([*args, str(context)], capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise DockerError(f"docker build failed for {tag}:\n{proc.stderr[-4000:]}")
    return proc.stdout.strip()


def run(
    image: str,
    command: list[str],
    *,
    mounts: tuple[Mount, ...] = (),
    network: bool = False,
    user: str | None = None,
    workdir: str | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 1800,
) -> RunResult:
    args = ["docker", "run", "--rm"]
    if not network:
        args += ["--network", "none"]
    if user:
        args += ["--user", user]
    if workdir:
        args += ["--workdir", workdir]
    for key, value in (env or {}).items():
        args += ["--env", f"{key}={value}"]
    for mount in mounts:
        args += ["--mount", mount.flag()]
    args += [image, *command]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return RunResult(proc.returncode, proc.stdout, proc.stderr)


def image_id(tag: str) -> str:
    proc = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", tag],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise DockerError(f"no such image: {tag}")
    return proc.stdout.strip()
