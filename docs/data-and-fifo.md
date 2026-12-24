# Ozon/WB Analytics — данные и FIFO

> Навигация: [SPEC.md](../SPEC.md). Нормативный документ проекта.

## 5. Модель данных

### 5.1. Общие правила

- Первичные ключи — целые `id`.
- Деньги — `Numeric(12,2)`, не `float`.
- Бизнес-даты — `Date`; технические отметки — `DateTime(timezone=True)`.
- `raw_payload` — JSON/Text.
- Для импортируемых сущностей — `source`, `external_id`, `updated_at` и уникальность `(source, external_id)`.
- Внутренний `products.sku` уникален. Внешние SKU площадок хранятся отдельно в `marketplace_listings`.

### 5.2. Таблицы

- `products`: `id`, `sku` unique, `name`, `created_at`.
- `marketplace_listings`: `id`, `product_id` FK, `marketplace` (`ozon`/`wb`), `external_sku`, `external_product_id` nullable, `created_at`; unique `(marketplace, external_sku)`; index `product_id`.
- `purchases`: `id`, `product_id` FK, `date`, `qty` > 0, `unit_price` >= 0, `created_at`; index `(product_id, date)`.
- `sales`: `id`, `product_id` FK, `marketplace`, `date`, `qty` > 0, `unit_price` >= 0, `status` default `sold_final`, `source` nullable, `external_id` nullable, `created_at`, `updated_at`; unique `(source, external_id)`; indexes `(date)`, `(product_id, date)`, `(marketplace, date)`.
- `expenses`: `id`, `sale_id` FK unique, `commission`, `logistics`, `advertising` (>= 0, default 0), `source` nullable, `external_id` nullable, `updated_at`; unique `(source, external_id)`.
- `fifo_allocations`: `id`, `sale_id` FK, `purchase_id` FK, `qty` > 0, `cost_per_unit` >= 0; unique `(sale_id, purchase_id)`; indexes `sale_id`, `purchase_id`. `cost_per_unit` — снимок цены партии на момент расчёта.
- `sync_watermarks`: `id`, `source`, `dataset`, `last_success_at`, `overlap_days` default 3, `updated_at`; unique `(source, dataset)`.
- `sync_runs`: `id`, `source`, `dataset`, `started_at`, `finished_at` nullable, `status` (`running`/`success`/`failed`), `rows_received`, `rows_upserted`, `rows_unrecognized`, `rows_discrepancies`, `error_message`; index `(source, started_at)`.
- `unrecognized_skus`: `id`, `source`, `external_sku`, `raw_payload`, `first_seen_at`, `last_seen_at`; unique `(source, external_sku)`.
- `discrepancies`: `id`, `sale_id` nullable FK, `source`, `external_id` nullable, `field`, `expected_value`, `actual_value`, `severity` (`warning`/`error`), `resolved` default false, `created_at`, `resolved_at` nullable; indexes `(resolved)`, `(sale_id)`.
- `users`: `id`, `username` unique, `password_hash`, `role` (`viewer`/`operator`/`admin`), `active` default true, `created_at`.

Не создаются: `return_requests`, `disputes`, `order_status_history`, отдельная таблица `financial_operations` (её роль выполняет `expenses`, привязанная к продаже).

### 5.3. ER-диаграмма

```mermaid
erDiagram
  PRODUCTS ||--o{ MARKETPLACE_LISTINGS : has
  PRODUCTS ||--o{ PURCHASES : has
  PRODUCTS ||--o{ SALES : has
  SALES ||--o{ FIFO_ALLOCATIONS : allocates
  PURCHASES ||--o{ FIFO_ALLOCATIONS : consumed_by
  SALES ||--o| EXPENSES : has
  SALES ||--o{ DISCREPANCIES : may_have
  USERS {
    int id PK
    string username
    string password_hash
    string role
  }
  PRODUCTS {
    int id PK
    string sku
    string name
  }
  MARKETPLACE_LISTINGS {
    int id PK
    int product_id FK
    string marketplace
    string external_sku
  }
  PURCHASES {
    int id PK
    int product_id FK
    date date
    int qty
    decimal unit_price
  }
  SALES {
    int id PK
    int product_id FK
    string marketplace
    date date
    int qty
    decimal unit_price
    string status
    string source
    string external_id
  }
  EXPENSES {
    int id PK
    int sale_id FK
    decimal commission
    decimal logistics
    decimal advertising
  }
  FIFO_ALLOCATIONS {
    int id PK
    int sale_id FK
    int purchase_id FK
    int qty
    decimal cost_per_unit
  }
  DISCREPANCIES {
    int id PK
    int sale_id FK
    string field
    string expected_value
    string actual_value
  }
```

### 5.4. Индексы и ограничения

- Check-ограничения: `qty > 0`, денежные поля `>= 0`, допустимые значения `marketplace`, `status`, `role`.
- Уникальность `(source, external_id)` должна работать и при `NULL`: в SQLite/PostgreSQL допускается несколько `NULL`, но не несколько одинаковых непустых пар.
- `expenses.sale_id` уникален: одна строка расходов на продажу в MVP.
- `fifo_allocations` пересоздаются для затронутого товара в одной транзакции.

## 6. FIFO и пересчёт

### 6.1. Чистая функция

`backend/app/shared/fifo.py` не работает с БД и не имеет побочных эффектов. Контракт:

```text
calculate_fifo(purchases, sales) -> FifoResult
```

- `purchases`: партии с `id`, `date`, `qty`, `unit_price`, отсортированные по `(date, id)`.
- `sales`: продажи с `id`, `date`, `qty`, `status`, отсортированные по `(date, id)`.
- Внутри одной даты поступления всегда идут раньше продаж.
- `FifoResult`: список аллокаций `(sale_id, purchase_id, qty, cost_per_unit)` и остатки партий.
- Если продажа не покрывается остатком, функция возвращает ошибку `InsufficientStock` с товаром, датой и нехваткой.

### 6.2. Пересчёт

- Любое изменение поступления, продажи или статуса продажи запускает полный пересчёт FIFO затронутого товара.
- Инкрементальное «дописывание» аллокаций запрещено: старые аллокации товара удаляются и создаются заново в той же транзакции.
- Пересчёт выполняется сервисом: он загружает данные, вызывает чистую функцию и сохраняет результат.
- При изменении товара или даты продажи пересчитываются оба затронутых товара/периода.
- При импорте пересчёт выполняется после применения всех валидных строк батча.

### 6.3. Backdated-валидация

Перед сохранением изменения проверяется весь временной ряд товара, а не только новая строка:

- если новая или изменённая продажа не покрыта остатком — операция отклоняется;
- если изменение делает невозможной более позднюю существующую продажу — операция тоже отклоняется;
- для ручного API возвращается `409 Conflict` с понятным сообщением;
- для импорта отклоняется весь батч, частичные записи не сохраняются;
- в БД не должно оставаться состояния, где FIFO-аллокации не покрывают продажи.

### 6.4. Статусы и FIFO

- `sold_final` и `sold_returnable` участвуют в FIFO и списывают остаток.
- Для `sold_returnable` отдельного резерва или таблицы блокировки нет: пока статус не изменён на `returned`, остаток уже уменьшен и созданы FIFO-аллокации.
- `returned` исключается из FIFO-расчёта и возвращает количество в исходные партии.
- Частичный возврат и возврат с датой в прошлом периоде в MVP не поддерживаются; [ADR-004](adr/004-returns-anchor.md) фиксирует это ограничение.
