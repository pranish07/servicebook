# syntax=docker.io/docker/dockerfile:1
FROM --platform=$BUILDPLATFORM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip install ".[dev]"

# COPY the rest of the backend in the final stage so the dependency layer is
# reused when only application code changes.
FROM builder AS runtime

WORKDIR /app
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./
COPY backend/docker-entrypoint.sh ./
RUN chmod +x ./docker-entrypoint.sh

ENV DATABASE_URL=postgresql+psycopg://servicebook:servicebook@db:5432/servicebook \
    REDIS_URL=redis://redis:6379/0 \
    BUSINESS_TIMEZONE=Asia/Kathmandu \
    ACCESS_TOKEN_TTL_MINUTES=15 \
    COOKIE_SECURE=true \
    CORS_ORIGINS=https://example.com \
    SEED_ON_START=false \
    RATE_LIMIT_ENABLED=true \
    DB_POOL_SIZE=20

EXPOSE 8000

# The API process runs the web server; the notification outbox worker runs as a
# separate container from the same image via command override in Compose.
CMD ["./docker-entrypoint.sh"]
