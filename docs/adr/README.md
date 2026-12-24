# Ozon/WB Analytics — архитектурные решения

Навигация: [SPEC.md](../../SPEC.md).

## 12. Архитектурные решения (ADR)

| ADR | Решение |
|---|---|
| [ADR-001](001-modular-monolith.md) | Модульный монолит и `public_api.py` |
| [ADR-002](002-full-fifo-recalculation.md) | Полный пересчёт FIFO и общий FIFO |
| [ADR-003](003-sqlite-mvp-postgresql-production.md) | SQLite в MVP и PostgreSQL в продакшене |
| [ADR-004](004-returns-anchor.md) | Возвраты как якорь |
| [ADR-005](005-marketplace-adapters-idempotent-import.md) | Адаптеры маркетплейсов и идемпотентный импорт |
| [ADR-006](006-financial-model-period-sql.md) | Финансовая модель, период и SQL-отчёт |
| [ADR-007](007-roles-auth.md) | Роли и авторизация |
| [ADR-008](008-transactional-composition-expense-identity.md) | Транзакционная композиция операций и идентичность импортируемых расходов |

Новый ADR добавляется отдельным файлом, после чего обновляются эта таблица и при необходимости [SPEC.md](../../SPEC.md).
