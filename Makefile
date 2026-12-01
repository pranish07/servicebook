.PHONY: help install check backend-check frontend-check test lint fmt typecheck migrations openapi up down smoke

help:
	@echo "install          install backend (venv) and frontend dependencies"
	@echo "check            run every gate CI runs"
	@echo "test             backend + frontend tests"
	@echo "up               docker compose up --build"
	@echo "down             docker compose down"
	@echo "smoke            hit /ready and the web root through Compose"
	@echo "openapi          export OpenAPI and regenerate frontend types"

install:
	cd backend && python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"
	cd frontend && npm ci

check: backend-check frontend-check

backend-check:
	cd backend && .venv/Scripts/ruff check . && .venv/Scripts/ruff format --check .
	cd backend && .venv/Scripts/mypy app
	cd backend && .venv/Scripts/pytest --cov=app --cov-fail-under=85
	cd backend && .venv/Scripts/python -m app.scripts.export_openapi > openapi.json
	cd backend && git diff --exit-code openapi.json

frontend-check:
	cd frontend && npm run lint && npm run format:check && npm run typecheck
	cd frontend && npm run test:run && npm run build

test:
	cd backend && .venv/Scripts/pytest
	cd frontend && npm run test:run

lint:
	cd backend && .venv/Scripts/ruff check .
	cd frontend && npm run lint

fmt:
	cd backend && .venv/Scripts/ruff format .
	cd frontend && npm run format

typecheck:
	cd backend && .venv/Scripts/mypy app
	cd frontend && npm run typecheck

migrations:
	cd backend && .venv/Scripts/alembic upgrade head

openapi:
	cd backend && .venv/Scripts/python -m app.scripts.export_openapi > openapi.json
	cd frontend && npm run generate:api

up:
	docker compose up --build

down:
	docker compose down

smoke:
	curl -fsS http://localhost:8080/ready
	curl -fsS -o /dev/null -w "%{http_code}\n" http://localhost:8080/
