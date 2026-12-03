"""Build the task environment image.

The shipped Dockerfile is canonical and is what judges and CI build. Machines
that reach the internet only through a TLS-inspecting proxy cannot build it as
is, so for those we build a local twin: the same Dockerfile with the proxy and
its CA bundle added right after FROM. The twin is never written into a task
package; validation points Harbor at it as a prebuilt image instead.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from synora import docker
from synora.harbor.packager import render_dockerfile
from synora.paths import CACHE
from synora.target import Target

_CA_IN_IMAGE = "/usr/local/share/synora-build-ca.pem"


@dataclass(frozen=True)
class BuildProxy:
    url: str
    ca_bundle: Path
    no_proxy: str

    @classmethod
    def from_env(cls) -> BuildProxy | None:
        url = os.environ.get("SYNORA_BUILD_PROXY")
        ca = os.environ.get("SYNORA_BUILD_CA_BUNDLE")
        if not url or not ca or not Path(ca).is_file():
            return None
        no_proxy = os.environ.get("SYNORA_BUILD_NO_PROXY", os.environ.get("NO_PROXY", ""))
        return cls(url=url, ca_bundle=Path(ca), no_proxy=no_proxy)

    def inject(self, dockerfile: str) -> str:
        block = "\n".join(
            [
                f"COPY build-ca.pem {_CA_IN_IMAGE}",
                f'ENV HTTPS_PROXY="{self.url}" https_proxy="{self.url}" \\',
                f'    NO_PROXY="{self.no_proxy}" no_proxy="{self.no_proxy}" \\',
                f"    GIT_SSL_CAINFO={_CA_IN_IMAGE} PIP_CERT={_CA_IN_IMAGE} \\",
                f"    SSL_CERT_FILE={_CA_IN_IMAGE} REQUESTS_CA_BUNDLE={_CA_IN_IMAGE} \\",
                f"    CURL_CA_BUNDLE={_CA_IN_IMAGE}",
            ]
        )
        lines = dockerfile.splitlines()
        index = next(i for i, line in enumerate(lines) if line.startswith("FROM "))
        return "\n".join([*lines[: index + 1], block, *lines[index + 1 :]]) + "\n"


def image_tag(target: Target) -> str:
    return f"synora/{target.slug}:{target.short_commit}"


def build_environment_image(target: Target) -> str:
    """Build the environment image for `target` and return its tag."""
    context = CACHE / "images" / f"{target.slug}-{target.short_commit}"
    if context.exists():
        shutil.rmtree(context)
    context.mkdir(parents=True)
    dockerfile = render_dockerfile(target)
    proxy = BuildProxy.from_env()
    if proxy:
        shutil.copyfile(proxy.ca_bundle, context / "build-ca.pem")
        dockerfile = proxy.inject(dockerfile)
    (context / "Dockerfile").write_text(dockerfile, encoding="utf-8")
    tag = image_tag(target)
    docker.build(context, tag, host_network=proxy is not None)
    return tag


def uses_local_twin() -> bool:
    return BuildProxy.from_env() is not None
