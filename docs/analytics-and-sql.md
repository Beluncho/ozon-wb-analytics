# Ozon/WB Analytics — аналитика и SQL

> Навигация: [SPEC.md](../SPEC.md). Нормативный документ проекта.

## 10. SQL-отчёт

- `backend/sql/report.sql` обязателен и используется для формирования отчётности.
- Запрос параметризован `:from_date` и `:to_date`.
- Возвращает строки по товару и площадке: `product_id`, `product_name`, `marketplace`, `qty_sold`, `revenue`, `cogs`, `expenses`, `profit`.
- Источники: `sales`, `fifo_allocations`, `expenses`, `products`.
- API выполняет запрос через SQLAlchemy `text()`, не заменяя его ORM-запросом.
- `report.sql` формирует P&L по товару и площадке; остатки и их стоимость считаются отдельным SQL-запросом `backend/sql/inventory.sql` на дату `to`.
- SQL должен быть совместим с SQLite прототипа и PostgreSQL продакшена; диалектные различия изолируются.
- Если отчёт возвращает пустой результат, API возвращает нулевые итоги и пустые массивы, а не ошибку.
