# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# ── System deps (curl for health-check probe) ────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# ── Install Python dependencies ───────────────────────────────────────────────
COPY pyproject.toml ./
RUN pip install --upgrade pip && pip install -e ".[dev]"

# ── Copy application source ───────────────────────────────────────────────────
COPY alembic.ini ./
COPY alembic/ ./alembic/
COPY app/ ./app/

# ── Non-root user for runtime security ───────────────────────────────────────
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser
USER appuser

EXPOSE 8000
