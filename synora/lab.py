"""The lab image: the task image plus analysis tools the gates need.

Task packages never use it. Gates that measure coverage or run mutants do, so the
tools they need never leak into what an agent or a judge sees.
"""

from __future__ import annotations

import shutil

from synora import docker
from synora.harbor.images import build_environment_image, uses_local_twin
from synora.paths import CACHE
from synora.target import Target

LAB_REQUIREMENTS = ("coverage==7.18.0",)


def lab_tag(target: Target) -> str:
    return f"synora/{target.slug}-lab:{target.short_commit}"


def build_lab_image(target: Target) -> str:
    base = build_environment_image(target)
    context = CACHE / "images" / f"{target.slug}-lab"
    if context.exists():
        shutil.rmtree(context)
    context.mkdir(parents=True)
    (context / "Dockerfile").write_text(
        "\n".join(
            [
                f"FROM {base}",
                "USER root",
                f"RUN python -m pip install {' '.join(LAB_REQUIREMENTS)}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    tag = lab_tag(target)
    docker.build(context, tag, host_network=uses_local_twin())
    return tag
