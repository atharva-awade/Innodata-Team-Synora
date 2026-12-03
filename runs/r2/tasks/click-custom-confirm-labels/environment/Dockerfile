# pallets/click at 8.5.1 (cf19179e8e2fd54c601378cec9e0d21bb12b6fb1), unmodified.
# The base image already ships git, so the build needs no system package manager.
FROM python:3.12-bookworm@sha256:5f0cc9bc924d72614831d2b1575de5d7c4114609a0d42ca60dfc2f0abca10dd6

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=0 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN useradd --create-home --uid 1000 agent

WORKDIR /app

RUN git init -q . \
 && git fetch -q --depth 1 https://github.com/pallets/click.git cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
 && git -c advice.detachedHead=false checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"

RUN python -m pip install flit_core==3.12.0 pytest==9.0.2 pluggy==1.6.0 iniconfig==2.3.0 packaging==26.0 pygments==2.20.0 \
 && python -m pip install --no-deps --no-build-isolation -e . \
 && chown -R agent:agent /app

USER agent
RUN git config --global --add safe.directory /app
