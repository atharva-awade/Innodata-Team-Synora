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

    def build_args(self) -> dict[str, str]:
        """Docker's predefined proxy build arguments: never stored in the image."""
        names = ("HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy")
        values = (self.url, self.url, self.no_proxy, self.no_proxy)
        return dict(zip(names, values, strict=True))

    def inject(self, dockerfile: str) -> str:
        # Only the CA bundle goes into the image: outbound TLS is inspected at run time
        # too. The proxy itself is passed with `build_args`, so RUN steps see it and the
        # finished image does not (a loopback proxy address would point at the container).
        # Such proxies only carry HTTPS, so apt is pointed at the HTTPS mirror and the CA.
        block = "\n".join(
            [
                f"COPY build-ca.pem {_CA_IN_IMAGE}",
                f"ENV GIT_SSL_CAINFO={_CA_IN_IMAGE} PIP_CERT={_CA_IN_IMAGE} \\",
                f"    SSL_CERT_FILE={_CA_IN_IMAGE} REQUESTS_CA_BUNDLE={_CA_IN_IMAGE} \\",
                f"    CURL_CA_BUNDLE={_CA_IN_IMAGE} NODE_EXTRA_CA_CERTS={_CA_IN_IMAGE}",
                "RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' "
                "/etc/apt/sources.list.d/debian.sources \\",
                f" && echo 'Acquire::https::CaInfo \"{_CA_IN_IMAGE}\";' "
                "> /etc/apt/apt.conf.d/99synora-ca",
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
    docker.build(context, tag, build_args=proxy_build_args())
    return tag


def proxy_build_args() -> dict[str, str]:
    proxy = BuildProxy.from_env()
    return proxy.build_args() if proxy else {}


def uses_local_twin() -> bool:
    return BuildProxy.from_env() is not None
