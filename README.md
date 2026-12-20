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

**ProcureStat** — веборієнтована інформаційна система для збору, зберігання, моніторингу та аналізу даних публічних закупівель України з відкритого API Prozorro та локальних файлів (`JSONL`, `CSV`). Система поєднує вебінтерфейс, REST API та CLI-інструменти.

### Основні можливості

- **Збір даних:** синхронний та асинхронний клієнти Prozorro API, пагінація, повторні запити, обмеження частоти запитів та імпорт файлів.
- **Вебінтерфейс:** інформаційна панель, каталог закупівель, пошук, фільтрація, сортування та аналітика.
- **Облікові записи:** реєстрація, автентифікація, профілі користувачів, обране, ролі та адміністрування.
- **Зберігання даних:** SQLAlchemy, SQLite, Alembic, транзакції, індекси, резервне копіювання та відновлення.
- **Спостережуваність:** структуровані JSON-логи, маскування чутливих даних та `X-Request-ID`.
- **Якість:** модульні, інтеграційні та E2E-тести, Ruff, Mypy, Vulture, Import Linter та GitHub Actions.

### Архітектура та технології

**Python 3.12+ · FastAPI · SQLAlchemy 2.0 · SQLite · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Playwright**

Проєкт використовує багатошарову архітектуру:

- `domain` — бізнес-моделі, правила та абстракції.
- `services` — прикладна логіка та сценарії використання.
- `adapters` — зовнішні API, файли та механізми зберігання.
- `interfaces` — вебінтерфейс, REST API та точки входу.

Документація: [docs/README.md](docs/README.md).

Архітектурні рішення: [ADR-001](docs/adr/001-architecture-and-technology-stack.md) · [ADR-002](docs/adr/002-database-and-persistence-strategy.md) · [ADR-003](docs/adr/003-prozorro-api-integration.md) · [ADR-004](docs/adr/004-authentication-and-authorization.md) · [ADR-005](docs/adr/005-testing-and-code-quality.md).

### Швидкий старт

Потрібні Python 3.12+ та Git.

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# Linux/macOS
source .venv/bin/activate

pip install -e ".[dev]"

# Створення .env
# Windows: Copy-Item .env.example .env
# Linux/macOS: cp .env.example .env
```

Згенеруйте секретний ключ:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Вставте отримане значення замість `change_me` у параметр `SESSION_SECRET_KEY` файлу `.env`. Для локального HTTP залиште `SESSION_HTTPS_ONLY=false`.

Запустіть міграції та застосунок:

```bash
alembic upgrade head
uvicorn procure_stat.app:app --reload
```

Доступні адреси:

- `/` — вебінтерфейс.
- `/docs` — документація REST API (Swagger).
- `/health` — перевірка працездатності.

Приклад CLI для локальних наборів даних:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Docker

Потрібні Docker та Docker Compose.

Створіть `.env` на основі `.env.example`, згенеруйте секретний ключ командою вище та встановіть його в `SESSION_SECRET_KEY`. Для локального HTTP використовуйте `SESSION_HTTPS_ONLY=false`.

Запустіть застосунок:

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app
```

Міграції бази даних запускаються автоматично перед стартом вебзастосунку.

- Вебінтерфейс: `http://localhost:8000`
- Перевірка працездатності: `http://localhost:8000/health`
- REST API: `http://localhost:8000/docs`

Зупиніть контейнери:

```bash
docker compose down
```

Дані зберігаються у Docker volume `procure-stat-data`. **Команда `docker compose down -v` видаляє volume разом із даними.**

Для production використовуйте HTTPS, встановіть `SESSION_HTTPS_ONLY=true` та зберігайте секрети поза репозиторієм.

### Тестування та якість коду

Запуск повного набору перевірок:

```bash
make check
```

Окремий запуск E2E-тестів:

```bash
python -m playwright install chromium
python -m pytest tests/e2e -v -o addopts=""
```

Основний CI workflow виконує статичний аналіз, перевірки архітектури та стандартні тести. Перевірки фронтенду виконуються окремим CI job, який запускає Stylelint та збірку CSS. Також CI перевіряє можливість збирання Docker-образу.

Для локальної перевірки фронтенду:

```bash
npm ci
npm run lint:scss
npm run build:css
```

### GNU Make у Windows

Для використання команд `Makefile` потрібен GNU Make. У Windows його можна встановити через WinGet:

```powershell
winget install --id GnuWin32.Make --exact
```

Перевірте, чи доступна команда:

```powershell
Get-Command make -ErrorAction SilentlyContinue
```

Якщо PowerShell не знаходить `make`, спочатку перевірте розташування `make.exe`. Якщо GNU Make встановлено в стандартну директорію GnuWin32, додайте її до `PATH` поточної сесії:

```powershell
$env:Path = "C:\Program Files (x86)\GnuWin32\bin;$env:Path"
```

Якщо GNU Make встановлено в іншій директорії, вкажіть відповідний шлях.

**Примітка:** ця зміна діє лише в поточній сесії PowerShell.

Перевірте встановлення:

```powershell
make --version
```

### Основні команди Makefile

- `make install` — встановлення проєкту та залежностей розробки.
- `make check` — повний набір перевірок якості та тестів.
- `make test` — запуск основних тестів.
- `make test-e2e` — запуск E2E-тестів.
- `make migrate` — застосування міграцій бази даних.
- `make docker-build` — збирання Docker-образу.
- `make docker-up` — збирання образу та запуск контейнерів.
- `make docker-down` — зупинка контейнерів.

### Production deployment

Production-версія ProcureStat розгортається на **Render** із використанням Docker. Для зберігання даних використовується PostgreSQL на Neon.

Під час розгортання застосовуються міграції Alembic, налаштовується HTTPS та використовуються production-параметри середовища. Секретні значення зберігаються в змінних середовища платформи, а не в репозиторії.

---

## English

### About

**ProcureStat** is a web-oriented information system for collecting, storing, monitoring, and analyzing Ukrainian public procurement data from the open Prozorro API and local files (`JSONL`, `CSV`). It combines a web interface, REST API, and CLI tools.

### Key Features

- **Data ingestion:** Synchronous and asynchronous Prozorro API clients, pagination, retries, rate limiting, and file import.
- **Web interface:** Dashboard, procurement catalog, search, filtering, sorting, and analytics.
- **User accounts:** Registration, authentication, profiles, watchlists, roles, and administration.
- **Persistence:** SQLAlchemy, SQLite, Alembic, transactions, indexes, backup, and restore.
- **Observability:** Structured JSON logs, sensitive-data redaction, and `X-Request-ID`.
- **Quality:** Unit, integration, and E2E tests, Ruff, Mypy, Vulture, Import Linter, and GitHub Actions.

### Architecture and Technology Stack

**Python 3.12+ · FastAPI · SQLAlchemy 2.0 · SQLite · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Playwright**

The project follows a layered architecture:

- `domain` — business models, rules, and abstractions.
- `services` — application logic and use cases.
- `adapters` — external APIs, files, and persistence.
- `interfaces` — Web UI, REST API, and entry points.

Documentation: [docs/README.md](docs/README.md).

Architecture Decision Records: [ADR-001](docs/adr/001-architecture-and-technology-stack.md) · [ADR-002](docs/adr/002-database-and-persistence-strategy.md) · [ADR-003](docs/adr/003-prozorro-api-integration.md) · [ADR-004](docs/adr/004-authentication-and-authorization.md) · [ADR-005](docs/adr/005-testing-and-code-quality.md).

### Quick Start

Requirements: Python 3.12+ and Git.

```bash
git clone https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git
cd piatkovskyi-procure-stat
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# Linux/macOS
source .venv/bin/activate

pip install -e ".[dev]"

# Create .env
# Windows: Copy-Item .env.example .env
# Linux/macOS: cp .env.example .env
```

Generate a secret key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Replace `change_me` in `SESSION_SECRET_KEY` in `.env` with the generated value. Keep `SESSION_HTTPS_ONLY=false` for local HTTP development.

Run database migrations and start the application:

```bash
alembic upgrade head
uvicorn procure_stat.app:app --reload
```

Available endpoints:

- `/` — Web UI.
- `/docs` — REST API documentation (Swagger).
- `/health` — health check.

CLI example for local datasets:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Docker

Requirements: Docker and Docker Compose.

Create `.env` from `.env.example`, generate a secret key using the command above, and set `SESSION_SECRET_KEY`. Use `SESSION_HTTPS_ONLY=false` for local HTTP development.

Start the application:

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app
```

Database migrations run automatically before the application starts.

- Web UI: `http://localhost:8000`
- Health check: `http://localhost:8000/health`
- REST API: `http://localhost:8000/docs`

Stop the containers:

```bash
docker compose down
```

Data is persisted in the Docker volume `procure-stat-data`. **`docker compose down -v` removes the volume and its data.**

For production, use HTTPS, set `SESSION_HTTPS_ONLY=true`, and keep secrets outside the repository.

### Testing and Code Quality

Run the complete quality and test suite:

```bash
make check
```

Run E2E tests separately:

```bash
python -m playwright install chromium
python -m pytest tests/e2e -v -o addopts=""
```

The main CI workflow runs static analysis, architecture checks, and standard tests. Frontend quality is checked in a separate CI job using Stylelint and CSS compilation. CI also verifies that the Docker image can be built.

Run frontend checks locally:

```bash
npm ci
npm run lint:scss
npm run build:css
```

### GNU Make on Windows

GNU Make is required to use the `Makefile` commands. On Windows, it can be installed using WinGet:

```powershell
winget install --id GnuWin32.Make --exact
```

Check whether the `make` command is available:

```powershell
Get-Command make -ErrorAction SilentlyContinue
```

If PowerShell cannot find `make`, first locate `make.exe`. If GNU Make is installed in the standard GnuWin32 directory, add it to the current session's `PATH`:

```powershell
$env:Path = "C:\Program Files (x86)\GnuWin32\bin;$env:Path"
```

If GNU Make is installed elsewhere, replace the example with the appropriate path.

**Note:** this change applies only to the current PowerShell session.

Verify the installation:

```powershell
make --version
```

### Main Makefile Commands

- `make install` — install the project and development dependencies.
- `make check` — run the complete quality and test checks.
- `make test` — run the main test suite.
- `make test-e2e` — run E2E tests.
- `make migrate` — apply database migrations.
- `make docker-build` — build the Docker image.
- `make docker-up` — build the image and start the containers.
- `make docker-down` — stop the containers.

### Production Deployment

The production version of ProcureStat is deployed on **Render** using Docker. PostgreSQL database hosting is provided by Neon.

The deployment uses Alembic migrations, HTTPS, and production environment settings. Secret values are configured through the platform's environment variables and are not stored in the repository.

---

## Author

**Максим Пятковський / Maksym Piatkovskyi** — [GitHub](https://github.com/maxpyatkovskyi699)
