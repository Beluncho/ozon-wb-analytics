# Ozon/WB Analytics — аналитика и SQL

> Навигация: [SPEC.md](../SPEC.md). Нормативный документ проекта.

## 10. SQL-отчёт

- `backend/sql/report.sql` обязателен и используется для строкового P&L по товару и площадке.
- Запрос параметризован `:from_date` и `:to_date`.
- Возвращает строки по товару и площадке: `product_id`, `product_name`, `marketplace`, `qty_sold`, `revenue`, `cogs`, `expenses`, `profit`, `margin_pct`.
- `margin_pct` считается как `ROUND(100.0 * profit / revenue, 1)`; при нулевой выручке — `0.0`. В API итоговая маржа остаётся в `totals.margin` и считается по тому же правилу half-up.
- `sale_expenses` агрегирует расходы по `sale_id`; в отчёт попадают только расходы продаж, отфильтрованных по `[from_date, to_date]`, поэтому расходы продаж вне периода не влияют на результат.
- Итоговый P&L за период (`revenue`, `cogs`, `expenses`, `profit`, `margin_pct`) возвращает отдельный `backend/sql/report_totals.sql` с теми же параметрами. `analytics.get_summary` берёт из него `totals`, а разбивки — из `report.sql`.
- `report.sql` и `report_totals.sql` намеренно дублируют CTE `sold`, `sale_expenses` и расчёт прибыли/маржи: первый формирует строки, второй — итоги. При изменении формулы прибыли, маржи или фильтра статусов обновить оба SQL-файла и тесты.
- Каноническое округление маржи для API выполняется в Python через `Decimal` и `ROUND_HALF_UP`. SQL-колонка `margin_pct` — вспомогательная для прямой проверки отчёта; в SQLite `ROUND` работает с `REAL`, поэтому на пограничных half-up значениях возможна разница в `0.1` с Python, а в PostgreSQL `numeric` точнее. Для API и приёмки использовать `totals.margin`; при требовании строгой идентичности SQL и API маржу нужно считать в приложении.
- Источники: `sales`, `fifo_allocations`, `expenses`, `products`.
- API выполняет запрос через SQLAlchemy `text()`, не заменяя его ORM-запросом.
- `inventory.sql` считает остатки и их стоимость на дату `to`.
- SQL должен быть совместим с SQLite прототипа и PostgreSQL продакшена; диалектные различия изолируются.
- Если отчёт возвращает пустой результат, API возвращает нулевые итоги и пустые массивы, а не ошибку.
