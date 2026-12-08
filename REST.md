# REST API — ProcureStat

**Base URL:** `http://127.0.0.1:8000`  
**OpenAPI:** `/openapi.json`  
**Swagger UI:** `/docs`

## 1. Контракт API

| Метод | Endpoint                    | Призначення                                    | Успішний код | Коди помилок       |
| ----- | --------------------------- | ---------------------------------------------- | ------------ | ------------------ |
| GET   | `/health`                   | Перевірка стану сервісу                        | 200          | 500, 503           |
| GET   | `/procurements`             | Список закупівель із фільтрацією та пагінацією | 200          | 422, 500, 503      |
| POST  | `/procurements`             | Створення закупівлі                            | 201          | 422, 500, 503      |
| GET   | `/procurements/{record_id}` | Отримання закупівлі за ID                      | 200          | 404, 422, 500, 503 |
| GET   | `/stats`                    | Статистика закупівель                          | 200          | 500, 503           |

### Основні параметри `GET /procurements`

| Параметр     | Призначення               | Обмеження                  |
| ------------ | ------------------------- | -------------------------- |
| `company`    | Фільтр за компанією       | Рядок                      |
| `category`   | Фільтр за категорією      | Рядок                      |
| `min_amount` | Мінімальна сума закупівлі | Від 0                      |
| `limit`      | Кількість записів         | 1–200, за замовчуванням 20 |
| `offset`     | Зміщення для пагінації    | Від 0, за замовчуванням 0  |

### Тіло `POST /procurements`

| Поле       | Тип             | Обов'язкове | Обмеження        |
| ---------- | --------------- | ----------- | ---------------- |
| `title`    | string          | Так         | 1–500 символів   |
| `company`  | string          | Ні          | Непорожній рядок |
| `amount`   | number або null | Ні          | Більше 0         |
| `category` | string          | Ні          | Непорожній рядок |

## 2. Приклади відповідей сервера

### 2.1. 200 OK — перевірка стану

**Запит:** `GET /health`

**Відповідь:**

```http
HTTP/1.1 200 OK
content-type: application/json
content-length: 32
server: uvicorn
```

```json
{
  "status": "ok",
  "procurements": 6
}
```

### 2.2. 200 OK — отримання списку закупівель

**Запит:** `GET /procurements?limit=20&offset=0`

**Відповідь:**

```http
HTTP/1.1 200 OK
content-type: application/json
content-length: 877
server: uvicorn
```

```json
{
  "items": [
    {
      "id": "0e4dbfa4-8a23-50eb-ab37-9667f3aaa33c",
      "title": "Server Rack Equipment",
      "company": "TechSupply",
      "amount": 12500.0,
      "category": "IT"
    },
    {
      "id": "4c22b159-27a6-54dd-a484-da9d70bbac9f",
      "title": "Server Rack Equipment",
      "company": "MaxTechSupply",
      "amount": 42000.0,
      "category": "IT"
    },
    {
      "id": "aca35b7d-6c81-5c5d-91ff-f183aa788995",
      "title": "Server Rack Equipment",
      "company": "MaxTechSupply",
      "amount": 52000.0,
      "category": "IT"
    },
    {
      "id": "e9ec44f3-2fc3-583a-b12c-01d4080b0613",
      "title": "Dev Workstation",
      "company": "Acme",
      "amount": 32000.0,
      "category": "IT"
    },
    {
      "id": "fe46ba46-519d-5362-b76c-cf40349edaa2",
      "title": "Тестова закупівля REST API",
      "company": "Вдома",
      "amount": 15000.0,
      "category": "ІТ"
    }
  ],
  "total": 6,
  "limit": 20,
  "offset": 0
}
```

### 2.3. 201 Created — створення закупівлі

**Запит:** `POST /procurements`

**Тіло запиту:**

```json
{
  "title": "Тестова закупівля REST API",
  "company": "Вдома",
  "amount": 15000,
  "category": "ІТ"
}
```

**Відповідь:**

```http
HTTP/1.1 201 Created
content-type: application/json
content-length: 156
server: uvicorn
```

```json
{
  "id": "fe46ba46-519d-5362-b76c-cf40349edaa2",
  "title": "Тестова закупівля REST API",
  "company": "Вдома",
  "amount": 15000.0,
  "category": "ІТ"
}
```

**Примітка щодо дублікатів.** Ідентифікатор формується детерміновано (`uuid5`) на основі нормалізованих полів закупівлі, а репозиторій виконує ідемпотентний запис (`session.merge`). При повторному надсиланні ідентичного запису дублікат у базі не створюється: загальна кількість записів не зростає, а повертається той самий ID.

### 2.4. 404 Not Found — запис не знайдено

**Запит:** `GET /procurements/999999`

**Відповідь:**

```http
HTTP/1.1 404 Not Found
content-type: application/json
content-length: 43
server: uvicorn
```

```json
{
  "detail": "Procurement '999999' not found"
}
```

### 2.5. 422 Unprocessable Entity — некоректний параметр

**Запит:** `GET /procurements?limit=-1`

**Відповідь:**

```http
HTTP/1.1 422 Unprocessable Entity
content-type: application/json
content-length: 145
server: uvicorn
```

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": ["query", "limit"],
      "msg": "Input should be greater than or equal to 1",
      "input": "-1",
      "ctx": {
        "ge": 1
      }
    }
  ]
}
```

### 2.6. 422 Unprocessable Entity — некоректне тіло запиту

**Запит:** `POST /procurements`

**Тіло запиту:**

```json
{
  "title": "",
  "company": "",
  "amount": -5,
  "category": ""
}
```

**Відповідь:**

```http
HTTP/1.1 422 Unprocessable Entity
content-type: application/json
content-length: 531
server: uvicorn
```

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "title"],
      "msg": "String should have at least 1 character",
      "input": "",
      "ctx": {
        "min_length": 1
      }
    },
    {
      "type": "string_too_short",
      "loc": ["body", "company"],
      "msg": "String should have at least 1 character",
      "input": "",
      "ctx": {
        "min_length": 1
      }
    },
    {
      "type": "greater_than",
      "loc": ["body", "amount"],
      "msg": "Input should be greater than 0",
      "input": -5,
      "ctx": {
        "gt": 0.0
      }
    },
    {
      "type": "string_too_short",
      "loc": ["body", "category"],
      "msg": "String should have at least 1 character",
      "input": "",
      "ctx": {
        "min_length": 1
      }
    }
  ]
}
```

### 2.7. 500 Internal Server Error — непередбачений виняток

Перевірено через `TestClient(app, raise_server_exceptions=False)` при виникненні непередбаченого `RuntimeError` у залежності сховища.

**Відповідь:**

```http
HTTP/1.1 500 Internal Server Error
content-type: text/plain; charset=utf-8
```

```text
Internal Server Error
```

### 2.8. 503 Service Unavailable — недоступність сховища

Перевірено інтеграційним тестом `test_storage_failure_returns_503`. Перевіряється обробник `SQLAlchemyError` у `create_app()`.

**Відповідь:**

```http
HTTP/1.1 503 Service Unavailable
content-type: application/json
```

```json
{
  "detail": "Storage unavailable"
}
```

## 3. Вимірювання розміру відповідей

Для оцінювання розміру відповідей виконано два запити з різними значеннями параметра `limit`.

| Запит                | Кількість записів | Content-Length |  Розмір |
| -------------------- | ----------------: | -------------: | ------: |
| `limit=20&offset=0`  |                 6 |       877 байт | 0,86 KB |
| `limit=100&offset=0` |                 6 |       878 байт | 0,86 KB |

Розмір обчислювався за формулою:

$$\text{Size (KB)} = \frac{\text{Length}}{1024}$$

В обох випадках сервер повернув 6 записів, оскільки загальна кількість закупівель у базі даних становила 6. Тому збільшення параметра `limit` не призвело до суттєвої зміни розміру відповіді.

## 4. Результати тестування

| HTTP-код  | Сценарій                            | Спосіб перевірки                                                        | Результат    |
| --------- | ----------------------------------- | ----------------------------------------------------------------------- | ------------ |
| 200       | Перевірка стану та отримання списку | Живий сервер (`curl.exe`), pytest                                       | Підтверджено |
| 201       | Створення закупівлі                 | Живий сервер (`curl.exe` / UTF-8 без BOM), pytest                       | Підтверджено |
| 404       | Отримання неіснуючого запису        | Живий сервер (`curl.exe`), pytest                                       | Підтверджено |
| 409 / 201 | Повторне надсилання дубліката       | pytest (`test_duplicate_create_does_not_multiply_records`)              | Підтверджено |
| 422       | Некоректні параметри та тіло запиту | Живий сервер (`curl.exe`), pytest                                       | Підтверджено |
| 500       | Непередбачена внутрішня помилка     | `TestClient(app, raise_server_exceptions=False)` (`RuntimeError`)       | Підтверджено |
| 503       | Недоступність сховища               | pytest (`test_storage_failure_returns_503`, обробник `SQLAlchemyError`) | Підтверджено |

## 5. Висновок

Під час тестування підтверджено роботу основних операцій REST API, створення записів, ідемпотентну обробку дублікатів, пагінацію, валідацію вхідних даних та перетворення збоїв сховища на HTTP 503 без витоку стек-трейсів.

Для перевірених сценаріїв сервер повертає відповідні HTTP-коди та структуровані відповіді.

Специфікація API доступна за адресою `/openapi.json`, інтерактивна документація — `/docs`.
