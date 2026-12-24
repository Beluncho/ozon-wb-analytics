# Ozon/WB Analytics — импорт и интеграции

> Навигация: [SPEC.md](../SPEC.md). Нормативный документ проекта.

## 7. Импорт и интеграции

### 7.1. Абстракция источника

```text
class MarketplaceSource(Protocol):
    source: str
    def fetch_sales(self, since: datetime | None) -> list[MarketplaceSaleDTO]: ...
    def fetch_expenses(self, since: datetime | None) -> list[MarketplaceExpenseDTO]: ...
```

- `JsonFileSource` читает `data/mock/ozon_postings.json` и `data/mock/wb_report.json`.
- В будущем `OzonApiSource` и `WbApiSource` реализуют тот же Protocol.
- `imports/service.py` зависит от `MarketplaceSource`, а не от конкретного класса.
- DTO продажи: `external_id`, `external_sku`, `date`, `qty`, `unit_price`, `status`, `expenses`.
- DTO расходов: `external_sale_id`, `commission`, `logistics`, `advertising`.

### 7.2. Мок-файлы и seed

Мок-файлы должны быть валидным JSON с явной схемой. Для демонстрации нужны:

- исходные поступления из ТЗ;
- исходные продажи и расходы из ТЗ;
- маппинги SKU для Ozon и WB;
- минимум один нераспознанный SKU для проверки SyncStatus.

Seed-сценарий должен создавать эталонные данные и быть идемпотентным: повторный запуск не дублирует записи.

### 7.3. Поток импорта

1. Создать `sync_runs` со статусом `running`.
2. Получить данные из адаптера с учётом `last_success_at - overlap_days`.
3. Для каждой продажи найти товар через `marketplace_listings`.
4. Если SKU не найден — сохранить/обновить `unrecognized_skus` и не участвовать в расчётах.
5. Если найден — upsert продажи по `(source, external_id)`.
6. Upsert расходов по `(source, external_id)` и привязка к продаже.
7. Если продажа изменилась задним числом — пересчитать FIFO затронутых товаров.
8. Зафиксировать расхождения по правилам раздела 7.5.
9. При успехе обновить `sync_watermarks.last_success_at` и закрыть `sync_runs` статусом `success`.
10. При ошибке откатить изменения батча, закрыть `sync_runs` статусом `failed`, watermark не двигать.

### 7.4. Идемпотентность и изменения задним числом

- Повторный импорт не создаёт дубли: ключ — `(source, external_id)`.
- Изменение даты, количества, цены или статуса обновляет существующую запись.
- Изменение задним числом запускает полный пересчёт FIFO, а не только пересчёт новых строк.
- Если импорт приводит к нехватке остатка, батч отклоняется целиком; ошибка попадает в `sync_runs.error_message`.

### 7.5. Нераспознанные SKU и расхождения

- Неизвестный `external_sku` → `unrecognized_skus`; запись не участвует в выручке, FIFO и остатках.
- Повторное появление того же SKU обновляет `last_seen_at` и `raw_payload`, не создавая дубль.
- Расход, который не удалось сопоставить с продажей, → `discrepancies` с `field = expense_mapping`, `severity = warning`; импорт продолжается, `rows_discrepancies` увеличивается.
- Конфликт двух разных строк продажи с одинаковым `(source, external_id)` или двух строк расходов с одинаковым `external_sale_id` и разными суммами в одном батче — блокирующая ошибка: батч откатывается, `sync_runs.status = failed`, `error_message` заполняется, `sync_watermarks` не двигаются. После отката сохраняется `discrepancies` с `field = import_conflict`, `severity = error`, `external_id` и JSON `expected_value`/`actual_value`; `rows_discrepancies` у упавшего запуска остаётся `0`, так как счётчик батча откатывается.
- Допустимые значения `discrepancies.severity`: `warning` и `error`.
- В MVP оператор видит проблемы в SyncStatus; интерфейс привязки SKU и ручного закрытия расхождений — развитие.

### 7.6. Водяные знаки

- `sync_watermarks` хранит `source`, `dataset`, `last_success_at`, `overlap_days`.
- Инкрементальное окно: `last_success_at - overlap_days`.
- Для мок-источника допускается полное чтение файла; watermark всё равно обновляется только при успехе.
- `overlap_days` — окно повторного чтения для поздних изменений количества, цены, статуса и расходов; по умолчанию `overlap_days = 3` для продаж и расходов, для будущих возвратов WB — 14 дней.

### 7.7. Webhook как эволюция

Webhook в прототипе не реализуется. В будущем:

- Ozon требует быстрый `200 OK`, обработка — асинхронно через очередь.
- WB повторяет доставку при неудаче, поэтому обязательна идемпотентность по внешнему ID.
- Нужны проверка подписи/секрета, журнал доставок, дедупликация и dead-letter очередь.
- Webhook не заменяет периодическую сверку: watermark + overlap остаются страховкой от пропущенных событий.
