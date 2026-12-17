# ProcureStat — Public Procurement Monitoring System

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

**ProcureStat** — веборієнтована система для збору, збереження та аналізу даних публічних закупівель України з відкритого API Prozorro та локальних файлів.

Система поєднує вебінтерфейс, REST API та CLI-інструменти для роботи із закупівлями й аналітичними даними.

### Основні можливості

- **Збір даних:** синхронний та асинхронний клієнти Prozorro API, пагінація, таймаути, повторні запити та обмеження частоти звернень.
- **Вебінтерфейс:** головна панель, каталог закупівель, пошук, фільтрація, сортування та аналітика.
- **Облікові записи:** реєстрація, авторизація, профілі та персональний список обраних закупівель.
- **Адміністрування:** керування користувачами, ролями, активністю облікових записів і синхронізацією даних.
- **База даних:** SQLAlchemy, SQLite, Alembic, транзакції, індекси та резервне копіювання.
- **Якість коду:** pytest, Mypy, Ruff та автоматизовані перевірки.

### Технології та архітектура

**Python 3.12+ · FastAPI · SQLAlchemy 2.0 · SQLite · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Mypy · Ruff**

Проєкт використовує багатошарову архітектуру: `domain`, `services`, `adapters`, `interfaces`. Це забезпечує розділення бізнес-логіки, доступу до даних та інтерфейсів застосунку.

### Швидкий старт

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat

python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

pip install -e .
```

Створіть `.env` на основі шаблону та застосуйте міграції:

```bash
# Windows PowerShell
Copy-Item .env.example .env

# Linux / macOS
cp .env.example .env

alembic upgrade head
```

### Запуск

```bash
uvicorn procure_stat.app:app --reload
```

- Вебзастосунок: http://127.0.0.1:8000/
- API-документація: http://127.0.0.1:8000/docs

CLI для обробки локальних даних:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Перевірки

```bash
pytest --ignore=tests/test_storage_benchmarks.py
mypy src tests
ruff check .
ruff format --check .
alembic check
```

---

## English

### About

**ProcureStat** is a web-oriented system for collecting, storing, and analyzing Ukrainian public procurement data from the open Prozorro API and local datasets.

It combines a web interface, REST API, and CLI tools for procurement data management and analytics.

### Key Features

- **Data ingestion:** Synchronous and asynchronous Prozorro API clients, pagination, timeouts, retries, and rate limiting.
- **Web interface:** Dashboard, procurement catalog, search, filtering, sorting, and analytics.
- **User accounts:** Registration, authentication, profiles, and personal procurement watchlists.
- **Administration:** User and role management, account activation, and data synchronization.
- **Database:** SQLAlchemy, SQLite, Alembic migrations, transactions, indexes, and backups.
- **Code quality:** pytest, Mypy, Ruff, and automated checks.

### Technology Stack

**Python 3.12+ · FastAPI · SQLAlchemy 2.0 · SQLite · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Mypy · Ruff**

The project follows a layered architecture consisting of `domain`, `services`, `adapters`, and `interfaces`, separating business logic, data access, and application interfaces.

### Quick Start

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat

python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

pip install -e .
```

Create `.env` from the example file and apply database migrations:

```bash
# Windows PowerShell
Copy-Item .env.example .env

# Linux / macOS
cp .env.example .env

alembic upgrade head
```

### Run the Application

```bash
uvicorn procure_stat.app:app --reload
```

- Web application: http://127.0.0.1:8000/
- API documentation: http://127.0.0.1:8000/docs

CLI usage:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Quality Checks

```bash
pytest --ignore=tests/test_storage_benchmarks.py
mypy src tests
ruff check .
ruff format --check .
alembic check
```

---

## Author

**Максим Пятковський / Maksym Piatkovskyi** — [GitHub](https://github.com/maxpyatkovskyi699)
