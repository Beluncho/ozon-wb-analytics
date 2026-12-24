# Ozon/WB Analytics — архитектура, контракты и доступ

> Навигация: [SPEC.md](../SPEC.md). Нормативный документ проекта.

## 4. Архитектура

### 4.1. Модульный монолит

Backend — FastAPI + SQLAlchemy 2.x (sync). Frontend — React + TypeScript (Vite). Прототип работает на SQLite; production-эволюция — PostgreSQL.

Модуль — самостоятельная папка с моделями, сервисами, роутером и единственной точкой входа `public_api.py`. Другие модули не импортируют `models.py`, `service.py` или `repository.py` чужого модуля напрямую.

```text
backend/app/
  config.py
  db.py
  main.py
  use_cases/
    fifo.py
    operations.py
  shared/
    fifo.py
    money.py
    errors.py
  modules/
    products/
      models.py
      schemas.py
      service.py
      public_api.py
      router.py
    purchases/
      ...
    sales/
      ...
    expenses/
      ...
    analytics/
      ...
    imports/
      adapters/
        base.py
        json_file.py
      service.py
      public_api.py
      router.py
    auth/
      ...
```

### 4.2. Карта модулей

| Модуль | Ответственность | Зависимости |
|---|---|---|
| `products` | Товары и маппинги SKU площадок | `shared` |
| `purchases` | Поступления и их валидация | `products.public_api`, `shared` |
| `sales` | Продажи, статусы, пересчёт FIFO | `products.public_api`, `shared` |
| `expenses` | Расходы, привязанные к продаже | `sales.public_api`, `shared` |
| `analytics` | Сводка, детализация, остатки, SQL-отчёт | `products`, `purchases`, `sales`, `expenses` через `public_api`, `shared` |
| `imports` | Импорт, адаптеры, водяные знаки, SyncLog, качество данных | `products`, `sales`, `expenses`, `shared` |
| `auth` | Пользователи, вход, роли | `shared` |
| `shared` | Чистые функции: FIFO, деньги, ошибки | нет |

Запрещены циклические зависимости. `shared` не импортирует модули. `analytics` не импортирует ORM-модели чужих модулей; для отчётности используется SQL-файл.

### 4.3. Контракт `public_api.py`

- Экспортирует функции и DTO, необходимые другим модулям.
- Не возвращает ORM-модели наружу, если можно вернуть DTO/простую структуру.
- Не содержит HTTP-специфики.
- Меняется осознанно: изменение публичной функции — повод проверить всех потребителей.
- Примеры: `products.public_api.find_by_marketplace_sku()`, `sales.public_api.create_sale()`, `analytics.public_api.get_summary()`.

### 4.4. Точки расширения

- Новый модуль добавляется папкой с `public_api.py`, моделями и роутером; существующие модули не переписываются.
- Новый маркетплейс добавляется адаптером, реализующим `MarketplaceSource`.
- Новый отчёт добавляется SQL-файлом и функцией `analytics.public_api`.
- Новое правило возвратов в будущем добавляется модулем `returns` и новым ADR, без переписывания FIFO-ядра.

### 4.5. Схема компонентов

```mermaid
flowchart LR
  UI[React UI] --> API[FastAPI]
  API --> AUTH[auth]
  API --> ANALYTICS[analytics]
  API --> PURCHASES[purchases]
  API --> SALES[sales]
  API --> EXPENSES[expenses]
  API --> IMPORTS[imports]
  IMPORTS --> ADAPTERS[MarketplaceSource adapters]
  IMPORTS --> PRODUCTS[products]
  IMPORTS --> SALES
  IMPORTS --> EXPENSES
  ANALYTICS --> PRODUCTS
  ANALYTICS --> PURCHASES
  ANALYTICS --> SALES
  ANALYTICS --> EXPENSES
  PURCHASES --> PRODUCTS
  SALES --> PRODUCTS
  EXPENSES --> SALES
  IMPORTS --> DB[(SQLite / PostgreSQL)]
  ANALYTICS --> SQL[report.sql]
  SQL --> DB
```

## 8. Контракты

### 8.1. Общие правила HTTP API

- Базовый префикс: `/api`.
- Даты в запросах и ответах: `YYYY-MM-DD`.
- Деньги в API: рубли с двумя знаками (Decimal/строка или число без потери точности).
- Аутентификация: токен в заголовке `Authorization: Bearer <token>`.
- Единый формат ошибки: `{ code: ..., message: ..., details: {...} }`.
- Коды: `401` не аутентифицирован, `403` нет роли, `404` не найдено, `409` конфликт/нехватка остатка, `422` валидация.

### 8.2. HTTP-эндпоинты

| Метод | Путь | Назначение | Роли |
|---|---|---|---|
| `GET` | `/api/health` | Статус приложения и БД | публично |
| `POST` | `/api/auth/login` | Вход по логину/паролю | публично |
| `GET` | `/api/auth/me` | Текущий пользователь и роль | все |
| `GET` | `/api/summary?from=&to=` | Итоги, разбивка по товарам/площадкам, остатки | все |
| `GET` | `/api/products` | Список товаров и маппингов | все |
| `GET` | `/api/products/{id}/details?from=&to=` | Детализация FIFO, расходов и операций | все |
| `GET` | `/api/purchases?from=&to=` | Список поступлений | operator, admin |
| `POST` | `/api/purchases` | Добавить поступление и пересчитать | operator, admin |
| `GET` | `/api/sales?from=&to=&marketplace=` | Список продаж | operator, admin |
| `GET` | `/api/sales/{id}` | Детализация продажи, FIFO и расходов | operator, admin |
| `POST` | `/api/sales` | Добавить продажу и пересчитать | operator, admin |
| `PUT` | `/api/sales/{id}/expenses` | Upsert расходов продажи | operator, admin |
| `POST` | `/api/import` | Запустить импорт мок-источника | operator, admin |
| `GET` | `/api/sync/status` | Водяные знаки, последний запуск, проблемы | operator, admin |
| `GET` | `/api/sync/logs?limit=` | Журнал запусков | admin |
| `GET` | `/api/data-quality` | Сводка качества данных | admin |

### 8.3. Ключевые тела запросов

- `POST /api/purchases`: `{product_id, date, qty, unit_price}`.
- `POST /api/sales`: `{product_id, marketplace, date, qty, unit_price, status?}`.
- `PUT /api/sales/{id}/expenses`: `{commission, logistics, advertising}`.
- `POST /api/import`: `{source: ozon | wb | all}`; если body пустой — импортировать `all`.
- `GET /api/summary`: возвращает `totals`, `by_product`, `by_marketplace`, `by_product_marketplace`, `inventory`.

### 8.4. Модульные контракты `public_api`

- `products.public_api`: `list_products()`, `get_product(id)`, `find_by_marketplace_sku(marketplace, external_sku)`.
- `purchases.public_api`: `list_purchases(from_date, to_date)`, `create_purchase(data)`.
- `sales.public_api`: `list_sales(...)`, `get_sale(id)`, `create_sale(data)`, `update_sale_status(id, status)`.
- `expenses.public_api`: `get_expense_for_sale(sale_id)`, `upsert_expense(sale_id, data)`.
- `analytics.public_api`: `get_summary(from_date, to_date)`, `get_product_details(product_id, from_date, to_date)`, `get_inventory(as_of)`.
- `imports.public_api`: `run_import(source)`.
- `auth.public_api`: `authenticate(username, password)`, `get_current_user(token)`.

## 9. Роли и безопасность

| Роль | Права |
|---|---|
| `viewer` | Dashboard, фильтр периода, детализация товара; без форм ввода |
| `operator` | Dashboard, SyncStatus, списки, формы корректировок, импорт, детализация |
| `admin` | Всё, включая Health, SyncLog, DataQuality |

В MVP:

- таблица `users` с тремя seed-пользователями;
- пароли хранятся только как хеши (bcrypt/argon2), не в открытом виде;
- вход по логину/паролю, без регистрации;
- backend проверяет роль на каждом защищённом эндпоинте;
- frontend скрывает недоступные разделы, но не заменяет проверку прав.

В продакшене: JWT/refresh или OIDC, аудит действий, блокировка после неудачных попыток, ротация секретов.
