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

**ProcureStat** — веборієнтована інформаційна система для збору, збереження, моніторингу та аналізу даних публічних закупівель України з відкритого API Prozorro та локальних файлів.

Система поєднує вебінтерфейс, REST API та CLI-інструменти, забезпечуючи роботу із закупівлями, користувацькими обліковими записами й аналітичними даними.

### Основні можливості

- **Збір даних:** синхронний та асинхронний клієнти Prozorro API, пагінація, таймаути, повторні запити та обмеження частоти звернень.
- **Вебінтерфейс:** інформаційна панель, каталог закупівель, пошук, фільтрація, сортування та аналітика.
- **Облікові записи:** реєстрація, авторизація, профілі користувачів і персональний список обраних закупівель.
- **Адміністрування:** керування користувачами, ролями, активністю облікових записів і синхронізацією даних.
- **REST API:** доступ до даних закупівель, статистики та перевірки працездатності системи.
- **База даних:** SQLAlchemy, SQLite, Alembic, транзакції, індекси та резервне копіювання.
- **Тестування:** модульні, інтеграційні та браузерні E2E-тести.
- **Контроль якості:** автоматизовані перевірки Ruff, Mypy, Vulture, Import Linter і pytest у GitHub Actions.

### Технології та архітектура

**Python 3.12+ · FastAPI · SQLAlchemy 2.0 · SQLite · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Playwright · Mypy · Ruff**

Проєкт використовує багатошарову архітектуру:

- `domain` — бізнес-моделі, правила та абстракції;
- `services` — прикладна логіка й сценарії роботи;
- `adapters` — інтеграція із зовнішніми API, файлами та базою даних;
- `interfaces` — вебінтерфейс, REST API та взаємодія із системою.

Таке розділення забезпечує незалежність бізнес-логіки від інфраструктури та спрощує тестування й подальший розвиток системи.

### Встановлення

Клонуйте репозиторій:

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat
```

Створіть і активуйте віртуальне середовище:

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate
```

Встановіть проєкт:

```bash
pip install -e .
```

Для запуску тестів та інструментів розробки встановіть додаткові залежності:

```bash
pip install -e ".[dev]"
```

Створіть файл конфігурації на основі шаблону:

```bash
# Windows PowerShell
Copy-Item .env.example .env

# Linux / macOS
cp .env.example .env
```

Застосуйте міграції бази даних:

```bash
alembic upgrade head
```

### Запуск

Запустіть вебзастосунок:

```bash
uvicorn procure_stat.app:app --reload
```

Після запуску доступні:

- Вебзастосунок: http://127.0.0.1:8000/
- Документація REST API: http://127.0.0.1:8000/docs
- Перевірка працездатності: http://127.0.0.1:8000/health

CLI для обробки локальних даних:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Тестування та перевірки якості

Запуск основного набору тестів:

```bash
pytest tests --ignore=tests/e2e
```

Запуск браузерних E2E-тестів окремо:

```bash
python -m playwright install chromium
python -m pytest tests/e2e -v -o addopts=""
```

Статичний аналіз і перевірки архітектури:

```bash
ruff check .
ruff format --check .
mypy src tests
vulture src tests scripts migrations --min-confidence 80
lint-imports
alembic check
```

Автоматизовані перевірки виконуються за допомогою GitHub Actions. Основний CI запускає статичний аналіз, перевірки архітектури та звичайний набір тестів. Браузерні E2E-тести запускаються в окремому workflow із встановленням Chromium.

---

## English

### About

**ProcureStat** is a web-oriented information system for collecting, storing, monitoring, and analyzing Ukrainian public procurement data from the open Prozorro API and local files.

The system combines a web interface, REST API, and CLI tools to support procurement data management, user accounts, and analytics.

### Key Features

- **Data ingestion:** Synchronous and asynchronous Prozorro API clients, pagination, timeouts, retries, and rate limiting.
- **Web interface:** Dashboard, procurement catalog, search, filtering, sorting, and analytics.
- **User accounts:** Registration, authentication, user profiles, and personal procurement watchlists.
- **Administration:** User and role management, account activation, and data synchronization.
- **REST API:** Access to procurement data, statistics, and application health checks.
- **Database:** SQLAlchemy, SQLite, Alembic migrations, transactions, indexes, and backups.
- **Testing:** Unit, integration, and browser-based end-to-end tests.
- **Code quality:** Automated Ruff, Mypy, Vulture, Import Linter, and pytest checks through GitHub Actions.

### Technology Stack and Architecture

**Python 3.12+ · FastAPI · SQLAlchemy 2.0 · SQLite · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Playwright · Mypy · Ruff**

The project follows a layered architecture:

- `domain` — business models, rules, and abstractions;
- `services` — application logic and use cases;
- `adapters` — integrations with external APIs, files, and databases;
- `interfaces` — web interface, REST API, and application entry points.

This separation keeps business logic independent of infrastructure and makes the system easier to test and extend.

### Installation

Clone the repository:

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat
```

Create and activate a virtual environment:

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate
```

Install the project:

```bash
pip install -e .
```

To install testing and development dependencies:

```bash
pip install -e ".[dev]"
```

Create the environment configuration file:

```bash
# Windows PowerShell
Copy-Item .env.example .env

# Linux / macOS
cp .env.example .env
```

Apply database migrations:

```bash
alembic upgrade head
```

### Running the Application

Start the web application:

```bash
uvicorn procure_stat.app:app --reload
```

Available endpoints:

- Web application: http://127.0.0.1:8000/
- REST API documentation: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

CLI example for processing local datasets:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Testing and Code Quality

Run the main test suite:

```bash
pytest tests --ignore=tests/e2e
```

Run browser-based E2E tests separately:

```bash
python -m playwright install chromium
python -m pytest tests/e2e -v -o addopts=""
```

Run static analysis and architecture checks:

```bash
ruff check .
ruff format --check .
mypy src tests
vulture src tests scripts migrations --min-confidence 80
lint-imports
alembic check
```

Automated checks run through GitHub Actions. The main CI workflow performs static analysis, architecture checks, and the standard test suite. Browser-based E2E tests run in a separate workflow that installs Chromium.

---

## Author

**Максим Пятковський / Maksym Piatkovskyi** — [GitHub](https://github.com/maxpyatkovskyi699)
