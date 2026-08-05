# Build a non-root, runtime-only API image for staging.
ARG MODELOPS_PYTHON_IMAGE=python:3.11-slim@sha256:00af38ae2ed311628970782e8a2d7f014d8909dbc63cb97bc0a158187f4db045
FROM ${MODELOPS_PYTHON_IMAGE} AS builder

ENV VIRTUAL_ENV=/opt/venv
RUN python -m venv "$VIRTUAL_ENV"
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
WORKDIR /build

COPY requirements-api.txt pyproject.toml README.md ./
COPY src ./src
COPY scripts/bootstrap_identity.py ./scripts/bootstrap_identity.py
RUN python -m pip install --upgrade pip \
    && python -m pip install --no-cache-dir --upgrade --force-reinstall "setuptools==83.0.0" \
    && pip install --no-cache-dir -r requirements-api.txt \
    && pip install --no-cache-dir --no-deps . \
    && python -m pip uninstall -y pip \
    && python -c "import importlib.util, importlib.metadata; assert importlib.util.find_spec('pip') is None; assert importlib.metadata.version('setuptools') == '83.0.0'"

FROM ${MODELOPS_PYTHON_IMAGE} AS runtime

ARG MODELOPS_GIT_SHA=unknown
ARG MODELOPS_BUILD_DATE=unknown
ARG MODELOPS_VERSION=0.4.1

LABEL org.opencontainers.image.title="ModelOps Control Plane API" \
      org.opencontainers.image.version="$MODELOPS_VERSION" \
      org.opencontainers.image.revision="$MODELOPS_GIT_SHA" \
      org.opencontainers.image.created="$MODELOPS_BUILD_DATE"

ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src

RUN python -m pip install --no-cache-dir --upgrade --force-reinstall "setuptools==83.0.0" \
    && python -m pip uninstall -y pip \
    && python -c "import importlib.util, importlib.metadata; assert importlib.util.find_spec('pip') is None; assert importlib.metadata.version('setuptools') == '83.0.0'" \
    && groupadd --system --gid 10001 modelops \
    && useradd --system --uid 10001 --gid 10001 --create-home --home-dir /home/modelops modelops \
    && mkdir -p /app/reports /app/data /tmp \
    && chown -R modelops:modelops /app /home/modelops

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /build/src ./src
COPY --from=builder /build/scripts ./scripts

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=6 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health/ready', timeout=3).read()"

CMD ["uvicorn", "modelops.serving.app:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30"]
