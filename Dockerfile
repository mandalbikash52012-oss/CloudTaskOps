# syntax=docker/dockerfile:1
# CloudTaskOps production image.
# Multi-stage build: dependencies are installed in a builder stage and only the
# virtual environment plus source code are copied into the small runtime stage.
# Base image tags are multi-architecture (linux/amd64 and linux/arm64).

# ---------- Stage 1: build the virtual environment ----------
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
# pip ships a third-party CycloneDX SBOM (bom.cdx.json) that lists stale build
# dependencies such as setuptools 70.3.0. Trivy reads it and reports a finding
# for a package that is not actually installed. Remove the stale metadata;
# Trivy still scans every real package in the image.
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt \
    && find /opt/venv -name bom.cdx.json -delete

# ---------- Stage 2: minimal runtime image ----------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000

# Patch base-image OS packages and remove the unused setuptools shipped by the
# base image. Both address HIGH-severity Trivy findings in CI. The virtualenv
# created in the builder stage is copied in later and is unaffected.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && /usr/local/bin/python -m pip uninstall -y setuptools \
    && find /usr/local -name bom.cdx.json -delete

# Run as a non-root user with no interactive shell.
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --home-dir /app appuser

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appgroup app ./app
COPY --chown=appuser:appgroup wsgi.py run.py ./
RUN mkdir -p /app/instance && chown -R appuser:appgroup /app

USER appuser
EXPOSE 8000

# No curl in a slim image, so use Python's standard library for the probe.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+__import__('os').environ.get('PORT','8000')+'/health', timeout=3).status == 200 else 1)" || exit 1

# One worker with threads keeps in-process Prometheus metrics consistent.
# Multiple workers need PROMETHEUS_MULTIPROC_DIR; see docs/MONITORING.md.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 60 --access-logfile - --error-logfile - wsgi:app"]
