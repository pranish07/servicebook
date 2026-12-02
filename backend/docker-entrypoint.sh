#!/bin/sh
# Container entrypoint: apply migrations, then start the API server.
#
# Render (and Docker Compose) run this as the image command, so no shell quoting
# is required in the platform's start command.
set -e

alembic upgrade head

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
