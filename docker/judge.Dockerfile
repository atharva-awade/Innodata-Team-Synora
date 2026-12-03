# The whole pipeline in one container, for judges.
#
# The repository is mounted at its own host path and the host's Docker socket is
# shared, so every container the pipeline starts is a sibling on the host and every
# bind mount it asks for names a real host path. `make judge` sets this up.
FROM python:3.12-bookworm@sha256:5f0cc9bc924d72614831d2b1575de5d7c4114609a0d42ca60dfc2f0abca10dd6

ARG DOCKER_VERSION=29.10.1
ARG COMPOSE_VERSION=5.7.1

RUN curl -fsSL "https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_VERSION}.tgz" \
      | tar -xz -C /usr/local/bin --strip-components=1 docker/docker \
 && mkdir -p /usr/local/lib/docker/cli-plugins \
 && curl -fsSL -o /usr/local/lib/docker/cli-plugins/docker-compose \
      "https://github.com/docker/compose/releases/download/v${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
 && chmod +x /usr/local/lib/docker/cli-plugins/docker-compose \
 && docker --version && docker compose version

# Dependencies only. The code itself comes from the mounted repository (PYTHONPATH),
# so what runs is exactly what is checked out.
COPY pyproject.toml README.md /opt/synora/
COPY synora/__init__.py /opt/synora/synora/__init__.py
RUN pip install --no-cache-dir "/opt/synora[models]" pytest==9.0.2 \
 && pip uninstall -y synora \
 && rm -rf /opt/synora

ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENTRYPOINT ["python", "-m", "synora.cli"]
