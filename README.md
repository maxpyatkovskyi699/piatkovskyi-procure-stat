# ProcureStat — Система моніторингу публічних закупівель Prozorro

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Mypy](https://img.shields.io/badge/Mypy-checked-blue)](https://mypy.readthedocs.io/)
[![CodeFactor](https://www.codefactor.io/repository/github/maxpyatkovskyi699/piatkovskyi-procure-stat/badge)](https://www.codefactor.io/repository/github/maxpyatkovskyi699/piatkovskyi-procure-stat)

## Про проєкт

**ProcureStat** — Python-застосунок для збору, обробки та аналізу даних про публічні закупівлі в Україні. Проєкт працює з відкритим API системи Prozorro та локальними наборами даних, забезпечує валідацію записів, ідемпотентне збереження в базі даних, REST API та CLI-інтерфейс.

## Основні можливості

- **Сховище даних і міграції:** декларативні моделі SQLAlchemy 2.0, патерн Repository, явне керування межами транзакцій, ідемпотентний запис без дублікатів, індексовані вибірки та версіонування схеми через Alembic.
- **Інтеграція зовнішнього API:** HTTP-клієнт (`httpx`) з окремими таймаутами з'єднання й читання, вибірковими повторами (exponential backoff + jitter, підтримка `Retry-After`), лінивою посторінковою пагінацією та захистом токенів у логах.
- **REST API на FastAPI:** типізовані схеми запитів і відповідей, ін'єкція залежностей (`Depends`), серверна фільтрація та пагінація, осмислені HTTP-помилки (`404`, `409`, `422`, `503`) без витоку трасування та документація OpenAPI (`/docs`).
- **Асинхронний збирач:** паралельне отримання сторінок через `asyncio` та `asyncio.gather` з обмеженням одночасних запитів семафором, спільною політикою повторів і мостом до синхронного конвеєра обробки.

## Архітектура та стек

<table>
  <thead>
    <tr>
      <th>Рівень системи</th>
      <th>Модуль / Стек</th>
      <th>Призначення</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td rowspan="2"><strong>Дані та сховище</strong></td>
      <td><code>domain/</code> (dataclasses, Pydantic)</td>
      <td>Незмінні моделі домену, інваріанти, валідація та нормалізація вхідних записів</td>
    </tr>
    <tr>
      <td><code>storage/</code> (SQLAlchemy 2.0, Alembic)</td>
      <td>ORM-таблиці, репозиторії, транзакції, ідемпотентний запис та міграції БД</td>
    </tr>
    <tr>
      <td rowspan="2"><strong>Збір та обробка</strong></td>
      <td><code>sources/</code> (HTTPX, asyncio, Semaphore)</td>
      <td>Синхронні й асинхронні джерела даних із таймаутами, ретраями та пагінацією</td>
    </tr>
    <tr>
      <td><code>services/</code> (генераторні конвеєри)</td>
      <td>Ледача потокова обробка, облік відхилених записів і оркестрація завантаження</td>
    </tr>
    <tr>
      <td><strong>Інтерфейси</strong></td>
      <td><code>api/</code> (FastAPI) та <code>cli.py</code></td>
      <td>REST API з OpenAPI-документацією та консольний запуск конвеєра й експорту</td>
    </tr>
    <tr>
      <td><strong>Контроль якості</strong></td>
      <td><code>pytest</code> (модульні, інтеграційні та бенчмарк-тести за шарами), <code>mypy</code>, <code>ruff</code></td>
      <td>Автотести за архітектурними шарами (модульні, інтеграційні, бенчмарки), сувора типізація та перевірка стилю коду</td>
    </tr>
  </tbody>
</table>

## Встановлення

### 1. Клонування репозиторію

```bash
git clone [https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git](https://github.com/maxpyatkovskyi699/piatkovskyi-procure-stat.git)
cd piatkovskyi-procure-stat

```

### 2. Створення віртуального середовища

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate

```

### 3. Встановлення залежностей

```bash
python -m pip install --upgrade pip
pip install -e .

```

## Використання та міграції

Застосування міграцій бази даних:

```bash
alembic upgrade head

```

Запуск обробки даних через CLI:

```bash
procure-stat data/large.jsonl --db data/procure_stat.db

```

## Перевірка якості та тестування

```bash
# Основний набір тестів
pytest --ignore=tests/test_storage_benchmarks.py

# Тести продуктивності
pytest tests/test_storage_benchmarks.py -s --no-cov

# Перевірка типів і стилю коду
mypy src tests
ruff check .

```

## Автор

**Максим Пятковський** — GitHub: [maxpyatkovskyi699](https://github.com/maxpyatkovskyi699)
