# ADR-003. SQLite в MVP и PostgreSQL в продакшене

> Навигация: [ADR index](README.md) · [SPEC.md](../../SPEC.md).


- **Контекст:** ТЗ допускает SQLite; production-контур должен работать с PostgreSQL.
- **Решение:** `DATABASE_URL` читается только через `os.getenv` в `config.py`; по умолчанию используется файл `data/ozon_wb_analytics.db` в корне проекта; вне `config.py` нет строк `sqlite`/`postgresql`. В прототипе схема создаётся `create_all()`, в продакшене — Alembic. Драйвер PostgreSQL — psycopg v3 (`postgresql+psycopg://`). Миграция данных — отдельный идемпотентный скрипт `scripts/migrate_sqlite_to_pg.py`; в MVP он не создаётся и не обязателен.
- **Последствия:** прототип запускается без внешней БД; production-путь описан, но не тормозит MVP.
