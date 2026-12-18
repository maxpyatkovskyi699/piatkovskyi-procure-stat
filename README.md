# ProcureStat - Public Procurement Monitoring System

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Mypy](https://img.shields.io/badge/Mypy-checked-blue)](https://mypy.readthedocs.io/)
[![CodeFactor](https://www.codefactor.io/repository/github/maxpyatkovskyi699/piatkovskyi-procure-stat/badge)](https://www.codefactor.io/repository/github/maxpyatkovskyi699/piatkovskyi-procure-stat)

**Аналітична система моніторингу публічних закупівель в Україні.**  
_An analytical system for monitoring public procurement in Ukraine._

**Live Demo:** https://procure-stat.onrender.com/

[Українська](#українська) | [English](#english)

---

## Українська

### Про проєкт

**ProcureStat** — веборієнтована інформаційна система для збору, збереження, моніторингу та аналізу даних публічних закупівель України з відкритого API Prozorro та локальних файлів (`JSONL`, `CSV`). Поєднує вебінтерфейс, REST API та CLI-інструменти.

**Робоча версія:** https://procure-stat.onrender.com/

### Основні можливості

- **Збір даних:** синхронний та асинхронний клієнти Prozorro API, пагінація, повторні запити, rate limiting та імпорт файлів.
- **Вебінтерфейс:** дашборд, каталог закупівель, пошук, фільтрація за компанією, категорією та сумою, сортування, пагінація й аналітика.
- **Облікові записи:** реєстрація, авторизація, профілі, список обраного, ролі та адміністрування.
- **Зберігання даних:** SQLAlchemy, SQLite та PostgreSQL, Alembic, транзакції, індекси, резервне копіювання та відновлення.
- **Безпека:** рольова авторизація, CSRF-захист, захищені сесії та контроль доступу до адміністративних маршрутів.
- **Спостережуваність:** структуровані JSON-логи, маскування чутливих даних та `X-Request-ID`.
- **Якість:** юніт-, інтеграційні та E2E-тести, Ruff, Mypy, Vulture, Import Linter і GitHub Actions.

### Архітектура та стек

**Python 3.12+ · FastAPI · SQLAlchemy 2 · SQLite · PostgreSQL · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Playwright**

- `domain` — бізнес-моделі, правила та абстракції.
- `services` — прикладна логіка та сценарії.
- `adapters` — зовнішні API, файли та сховища даних.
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
```

Створіть `.env` на основі `.env.example`:

```powershell
Copy-Item .env.example .env
```

Згенеруйте секретний ключ:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Вставте його замість `change_me` у `SESSION_SECRET_KEY` файлу `.env`. Для локального HTTP залиште `SESSION_HTTPS_ONLY=false`.

Запустіть міграції та застосунок:

```bash
alembic upgrade head
uvicorn procure_stat.app:app --reload
```

Доступні адреси:

- `/` — вебінтерфейс.
- `/docs` — Swagger API.
- `/health` — перевірка працездатності.

CLI для локальних даних:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Docker

Потрібні Docker та Docker Compose v2.

Створіть `.env` з `.env.example`, згенеруйте секретний ключ та встановіть `SESSION_SECRET_KEY`. Для локального HTTP задайте `SESSION_HTTPS_ONLY=false`.

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app
```

Міграції запускаються автоматично перед стартом вебзастосунку.

- Вебінтерфейс: http://localhost:8000
- Health check: http://localhost:8000/health

Зупинка:

```bash
docker compose down
```

Дані зберігаються у volume `procure-stat-data`. Команда `docker compose down -v` видаляє volume разом із даними.

### Production Deployment

Проєкт розгорнуто на **Render** із використанням **Neon PostgreSQL**.

- **Application hosting:** Render.
- **Database hosting:** Neon PostgreSQL.
- **Runtime:** Docker.
- **Database migrations:** Alembic.
- **Health check:** `/health`.
- **HTTPS:** забезпечується production-платформою.

**Production URL:** https://procure-stat.onrender.com/

Production-конфігурація використовує змінні середовища для підключення до PostgreSQL та налаштування захищених сесій. Секрети зберігаються в налаштуваннях середовища Render і не включаються до репозиторію.

### Тестування та якість коду

Для виконання команд `Makefile` потрібен GNU Make.

**Встановлення у Windows**

За наявності WinGet встановіть GNU Make:

```powershell
winget install --id GnuWin32.Make --exact
```

Перевірте, чи доступна команда:

```powershell
Get-Command make -ErrorAction SilentlyContinue
```

Якщо PowerShell не знаходить `make`, знайдіть виконуваний файл:

```powershell
Get-ChildItem -Path $env:ProgramFiles, ${env:ProgramFiles(x86)} -Filter make.exe -File -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName
```

Якщо файл знайдено, додайте його директорію до `PATH` поточної сесії PowerShell. Наприклад, якщо `make.exe` знаходиться в `C:\Program Files (x86)\GnuWin32\bin`:

```powershell
$env:Path = "C:\Program Files (x86)\GnuWin32\bin;$env:Path"
```

**Примітка:** вкажіть власну директорію, якщо `make.exe` знаходиться в іншому місці. Зміна `PATH` через `$env:Path` діє лише в поточній сесії PowerShell.

Перевірте встановлення:

```powershell
make --version
```

**Запуск повного набору перевірок**

```bash
make check
```

E2E-тести:

```bash
python -m playwright install chromium
python -m pytest tests/e2e -v -o addopts=""
```

Основний CI виконує статичний аналіз, перевірки архітектури та стандартні тести. E2E-тести запускаються в окремому workflow.

Інші команди `Makefile`: `make install`, `make test`, `make test-e2e`, `make migrate`, `make docker-build`, `make docker-up`, `make docker-down`.

---

## English

### About

**ProcureStat** is a web-oriented information system for collecting, storing, monitoring, and analyzing Ukrainian public procurement data from the open Prozorro API and local files (`JSONL`, `CSV`). It combines a web interface, REST API, and CLI tools.

**Live Demo:** https://procure-stat.onrender.com/

### Key Features

- **Data ingestion:** Synchronous and asynchronous Prozorro API clients, pagination, retries, rate limiting, and file import.
- **Web interface:** Dashboard, procurement catalog, search, filtering by company, category and amount, sorting, pagination, and analytics.
- **User accounts:** Registration, authentication, profiles, watchlists, roles, and administration.
- **Persistence:** SQLAlchemy, SQLite and PostgreSQL, Alembic, transactions, indexes, backup, and restore.
- **Security:** Role-based authorization, CSRF protection, secure sessions, and protected administrative routes.
- **Observability:** Structured JSON logs, sensitive-data redaction, and `X-Request-ID`.
- **Quality:** Unit, integration, and E2E tests, Ruff, Mypy, Vulture, Import Linter, and GitHub Actions.

### Architecture and Stack

**Python 3.12+ · FastAPI · SQLAlchemy 2 · SQLite · PostgreSQL · Alembic · Pydantic · HTTPX · asyncio · Jinja2 · SCSS · JavaScript · pytest · Playwright**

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
```

Create `.env` from `.env.example`:

```powershell
Copy-Item .env.example .env
```

Generate a secret key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Replace `SESSION_SECRET_KEY=change_me` in `.env` with the generated value. Keep `SESSION_HTTPS_ONLY=false` for local HTTP development.

Run migrations and start the application:

```bash
alembic upgrade head
uvicorn procure_stat.app:app --reload
```

Endpoints:

- `/` — Web UI.
- `/docs` — Swagger API.
- `/health` — health check.

CLI example:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db
```

### Docker

Requirements: Docker and Docker Compose v2.

Create `.env` from `.env.example`, generate a secret key, and set `SESSION_SECRET_KEY`. Set `SESSION_HTTPS_ONLY=false` for local HTTP.

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app
```

Database migrations run automatically before the application starts.

- Web UI: http://localhost:8000
- Health check: http://localhost:8000/health

Stop the containers:

```bash
docker compose down
```

Data is persisted in the `procure-stat-data` volume. **`docker compose down -v` removes the volume and its data.**

### Production Deployment

ProcureStat is deployed on **Render** with **Neon PostgreSQL**.

- **Application hosting:** Render.
- **Database hosting:** Neon PostgreSQL.
- **Runtime:** Docker.
- **Database migrations:** Alembic.
- **Health check:** `/health`.
- **HTTPS:** provided by the production platform.

**Production URL:** https://procure-stat.onrender.com/

Production configuration uses environment variables for PostgreSQL connectivity and secure session settings. Secrets are stored in Render environment settings and are not committed to the repository.

### Testing and Code Quality

GNU Make is required to run `Makefile` commands.

**Installation on Windows**

If WinGet is available, install GNU Make:

```powershell
winget install --id GnuWin32.Make --exact
```

Check whether the `make` command is available:

```powershell
Get-Command make -ErrorAction SilentlyContinue
```

If PowerShell cannot find `make`, locate the executable:

```powershell
Get-ChildItem -Path $env:ProgramFiles, ${env:ProgramFiles(x86)} -Filter make.exe -File -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName
```

If the executable is found, add its directory to the `PATH` of the current PowerShell session. For example, if `make.exe` is located in `C:\Program Files (x86)\GnuWin32\bin`:

```powershell
$env:Path = "C:\Program Files (x86)\GnuWin32\bin;$env:Path"
```

**Note:** replace the example with your actual directory if `make.exe` is installed elsewhere. Changes made through `$env:Path` apply only to the current PowerShell session.

Verify the installation:

```powershell
make --version
```

**Run the complete quality and test suite**

```bash
make check
```

Run E2E tests:

```bash
python -m playwright install chromium
python -m pytest tests/e2e -v -o addopts=""
```

The main CI workflow runs static analysis, architecture checks, and standard tests. E2E tests run in a separate workflow.

Other `Makefile` targets: `make install`, `make test`, `make test-e2e`, `make migrate`, `make docker-build`, `make docker-up`, `make docker-down`.

---

## Author

**Максим Пятковський / Maksym Piatkovskyi** — [GitHub](https://github.com/maxpyatkovskyi699)
