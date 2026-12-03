"""Export the repository tree exactly as it sits in the task image."""

from __future__ import annotations

import io
import shutil
import subprocess
import tarfile
from pathlib import Path

from synora.docker import DockerError
from synora.harbor.images import build_environment_image
from synora.paths import CACHE
from synora.target import Target


def export_source(target: Target, refresh: bool = False) -> Path:
    """Copy /app from the task image to the host cache and return that folder."""
    destination = CACHE / "source" / f"{target.slug}-{target.short_commit}"
    if destination.exists() and not refresh:
        return destination
    image = build_environment_image(target)
    proc = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            image,
            "tar",
            "-C",
            "/app",
            "--exclude=.git",
            "-cf",
            "-",
            ".",
        ],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise DockerError(proc.stderr.decode(errors="replace")[-2000:])
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as archive:
        archive.extractall(destination, filter="data")
    return destination
