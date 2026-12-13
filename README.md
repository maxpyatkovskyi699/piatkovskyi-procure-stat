# ProcureStat — Система моніторингу публічних закупівель Prozorro

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Mypy](https://img.shields.io/badge/Mypy-checked-blue)](https://mypy.readthedocs.io/)
[![CodeFactor](https://www.codefactor.io/repository/github/maxpyatkovskyi699/piatkovskyi-procure-stat/badge)](https://www.codefactor.io/repository/github/maxpyatkovskyi699/piatkovskyi-procure-stat)

**Аналітична система моніторингу публічних закупівель в Україні.**  
_An analytical system for monitoring public procurement in Ukraine._

[Українська](#українська) | [English](#english)

---

## Українська

### Про проєкт

**ProcureStat** — Python-застосунок для збору, валідації, збереження та аналізу даних публічних закупівель із відкритого API Prozorro та локальних файлів (CSV, JSONL). Проєкт надає CLI-конвеєр обробки даних і REST API з інтерактивною документацією OpenAPI.

### Основні можливості

- **Збір даних:** синхронний та асинхронний клієнти (`httpx`, `asyncio`), таймаути, повторні запити з exponential backoff і jitter, лінива пагінація та захист секретів у логах.
- **Сховище:** SQLAlchemy 2.0, патерн Repository, транзакції, ідемпотентний запис та міграції Alembic.
- **REST API:** FastAPI, типізовані схеми Pydantic, серверна фільтрація й пагінація, структуровані помилки та `/docs`.
- **Якість коду:** автоматизовані тести `pytest`, перевірка типів `mypy` та лінтер `ruff`.

### Архітектура та стек

| Шар         | Директорія         | Призначення                                             |
| ----------- | ------------------ | ------------------------------------------------------- |
| Domain      | `domain/`          | Доменні моделі, винятки, парсинг, нормалізація та порти |
| Services    | `services/`        | Бізнес-логіка, конвеєри обробки й аналітика             |
| Adapters    | `adapters/`        | Інтеграція з Prozorro, файлами та базою даних           |
| Interfaces  | `interfaces/`      | FastAPI-роути, схеми, залежності й обробники помилок    |
| Entrypoints | `app.py`, `cli.py` | Точки входу для REST API та CLI                         |

**Стек:** Python 3.12+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic, HTTPX, asyncio, SQLite, pytest, Mypy, Ruff.

### Швидкий старт

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate

pip install -e .
```

Створіть файл конфігурації `.env` на основі `.env.example`:

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```bash
# Linux / macOS
cp .env.example .env
```

Застосуйте міграції:

```bash
alembic upgrade head
```

### Запуск і тестування

```bash
# CLI: обробка локального набору даних
procure-stat data/large.jsonl --db data/procure_stat.db

# REST API
uvicorn procure_stat.app:app --reload

# Тести
pytest --ignore=tests/test_storage_benchmarks.py

# Перевірка типів і стилю коду
mypy src tests
ruff check .
```

Інтерактивна документація API: http://127.0.0.1:8000/docs

### Основні ендпоїнти API

| Метод  | Ендпоїнт                    | Призначення                      |
| ------ | --------------------------- | -------------------------------- |
| `GET`  | `/health`                   | Перевірка працездатності сервісу |
| `GET`  | `/procurements`             | Отримання списку закупівель      |
| `POST` | `/procurements`             | Створення запису закупівлі       |
| `GET`  | `/procurements/{record_id}` | Отримання закупівлі за ID        |
| `GET`  | `/stats`                    | Агрегована статистика            |

Детальна технічна документація доступна в каталозі `docs/`.

---

## English

### About the Project

**ProcureStat** is a Python application for collecting, validating, storing, and analyzing Ukrainian public procurement data from the open Prozorro API and local datasets (CSV, JSONL). It provides a CLI data pipeline and a FastAPI REST API with interactive OpenAPI documentation.

### Key Features

- **Data Ingestion:** Synchronous and asynchronous clients (`httpx`, `asyncio`), timeouts, exponential backoff retries with jitter, lazy pagination, and log redaction.
- **Persistence:** SQLAlchemy 2.0, Repository pattern, transactions, idempotent writes, and Alembic migrations.
- **REST API:** FastAPI, typed Pydantic schemas, server-side filtering and pagination, structured error responses, and `/docs`.
- **Code Quality:** Automated `pytest` suite, static type checking with `mypy`, and linting with `ruff`.

### Architecture & Tech Stack

| Layer       | Directory          | Responsibility                                               |
| ----------- | ------------------ | ------------------------------------------------------------ |
| Domain      | `domain/`          | Domain models, exceptions, parsing, normalization, and ports |
| Services    | `services/`        | Business logic, processing pipelines, and analytics          |
| Adapters    | `adapters/`        | Prozorro API, file handling, and database integration        |
| Interfaces  | `interfaces/`      | FastAPI routes, schemas, dependencies, and error handlers    |
| Entrypoints | `app.py`, `cli.py` | Entry points for the REST API and CLI                        |

**Stack:** Python 3.12+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic, HTTPX, asyncio, SQLite, pytest, Mypy, Ruff.

### Quick Start

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate

pip install -e .
```

Create a `.env` file from `.env.example`:

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```bash
# Linux / macOS
cp .env.example .env
```

Apply database migrations:

```bash
alembic upgrade head
```

### Usage & Testing

```bash
# CLI: process a local dataset
procure-stat data/large.jsonl --db data/procure_stat.db

# Start the REST API
uvicorn procure_stat.app:app --reload

# Run tests
pytest --ignore=tests/test_storage_benchmarks.py

# Check types and code style
mypy src tests
ruff check .
```

Interactive API documentation: http://127.0.0.1:8000/docs

### Main API Endpoints

| Method | Endpoint                    | Description                    |
| ------ | --------------------------- | ------------------------------ |
| `GET`  | `/health`                   | Check service health           |
| `GET`  | `/procurements`             | Retrieve procurement records   |
| `POST` | `/procurements`             | Create a procurement record    |
| `GET`  | `/procurements/{record_id}` | Retrieve a procurement by ID   |
| `GET`  | `/stats`                    | Retrieve aggregated statistics |

Detailed technical documentation is available in the `docs/` directory.

---

## Автор / Author

**Максим Пятковський / Maksym Piatkovskyi** — [GitHub](https://github.com/maxpyatkovskyi699)
