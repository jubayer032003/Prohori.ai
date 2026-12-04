.PHONY: setup dev migrate seed test lint build down

setup:
	cd backend && python -m pip install -e ".[dev]"
	cd frontend && pnpm install

dev:
	docker compose up --build

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python -m prohori.adapters.persistence.seed

test:
	cd backend && pytest

lint:
	cd backend && ruff check . && ruff format --check .
	cd frontend && pnpm lint && pnpm typecheck

build:
	cd frontend && pnpm build

down:
	docker compose down
