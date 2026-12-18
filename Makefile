.PHONY: install lint format typecheck test test-e2e check migrate revision run docker-build docker-up docker-down docker-logs clean

install:
	python -m pip install -e ".[dev]"

lint:
	ruff check .

format:
	ruff check . --fix
	ruff format .

typecheck:
	mypy

test:
	pytest

test-e2e:
	pytest tests/e2e

check:
	ruff check .
	ruff format --check .
	mypy
	vulture src tests scripts migrations --min-confidence 80
	lint-imports
	pytest

migrate:
	alembic upgrade head

revision:
	alembic revision --autogenerate -m "$(message)"

run:
	uvicorn procure_stat.app:app --reload

docker-build:
	docker compose build

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f app

clean:
	python -c "import shutil; from pathlib import Path; [shutil.rmtree(p, ignore_errors=True) for p in [Path('.pytest_cache'), Path('.ruff_cache'), Path('.mypy_cache'), Path('htmlcov')]]"