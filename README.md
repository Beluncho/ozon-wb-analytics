# Ozon/WB Analytics

Прототип внутренней управленческой аналитики для продавца на Ozon и Wildberries: выручка, FIFO-себестоимость, расходы, прибыль, маржинальность, остатки, корректировки, импорт и качество данных.

## Документация

Начните с [SPEC.md](SPEC.md) — карты нормативных источников. Полная структура документации:

| Документ | Содержание |
|---|---|
| [SPEC.md](SPEC.md) | Точка входа, приоритет источников и карта документов |
| [docs/product.md](docs/product.md) | Цель, границы MVP, финансовая модель и требования |
| [docs/architecture.md](docs/architecture.md) | Модули, API-контракты, роли и безопасность |
| [docs/data-and-fifo.md](docs/data-and-fifo.md) | Модель данных, ограничения, FIFO и backdated-пересчёт |
| [docs/imports.md](docs/imports.md) | Импорт, адаптеры, watermark и качество данных |
| [docs/analytics-and-sql.md](docs/analytics-and-sql.md) | SQL-отчёты и остатки |
| [docs/testing.md](docs/testing.md) | Автоматические тесты и критерии приёмки |
| [docs/adr/README.md](docs/adr/README.md) | Архитектурные решения ADR-001–008 |
| [docs/task-3-answers.md](docs/task-3-answers.md) | Ответы на задание №3 |
| [docs/roadmap.md](docs/roadmap.md) | Roadmap и приоритеты развития |
| [docs/ui-scenarios.md](docs/ui-scenarios.md) | Сценарии ручной проверки через интерфейс |
| [DESIGN.md](DESIGN.md) | UI/UX, маршруты, состояния и визуальные правила |
| [AGENTS.md](AGENTS.md) | Правила выполнения и ограничения для разработки |

## Быстрый запуск

```powershell
docker-compose up --build
```

- UI: http://localhost:3000
- API: http://localhost:8000/api/health
- Документация API: http://localhost:8000/docs

Сбросить локальную БД прототипа: `docker-compose down -v`.

Демо-пользователи:

| Роль | Логин | Пароль | Первый экран |
|---|---|---|---|
| `viewer` | `viewer` | `viewer123` | Dashboard |
| `operator` | `operator` | `operator123` | SyncStatus |
| `admin` | `admin` | `admin123` | Dashboard |

Период демо-данных — `01.12.2026–31.12.2026`.

Локальный запуск без Docker:

```powershell
cd backend
python -m pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload
```

```powershell
cd frontend
npm install
npm run dev
```

## Проверка через интерфейс

Полный пошаговый набор для Chrome/Firefox находится в [docs/ui-scenarios.md](docs/ui-scenarios.md). Он покрывает вход под каждой ролью, эталонный Dashboard, повторный импорт, поступление задним числом, отказ при нехватке остатка, изменение расходов, Admin-разделы, пустой период и состояния ошибки.

Для чистого прогона используйте `docker-compose down -v && docker-compose up --build`. Быстрый ориентир для Dashboard за декабрь 2026: выручка `6 900,00 ₽`, COGS `4 000,00 ₽`, расходы `1 290,00 ₽`, прибыль `1 610,00 ₽`, маржинальность `23,3%`, остатки `2 800,00 ₽`.

## Автоматическая проверка

```powershell
cd backend
pytest
```

```powershell
cd frontend
npm run build
```

## Архитектура и инварианты

- Backend: FastAPI, SQLAlchemy 2.x sync, Pydantic, SQLite в MVP.
- Frontend: React + TypeScript + Vite без тяжёлых UI-библиотек.
- Модульный монолит: `products`, `purchases`, `sales`, `expenses`, `analytics`, `imports`, `auth`; межмодульные вызовы идут через `public_api.py`.
- Изменения операций и полный пересчёт FIFO выполняют транзакционные сценарии из `backend/app/use_cases/`.
- `backend/sql/report.sql` строит P&L по товару и площадке с `margin_pct`, `report_totals.sql` — итоговый P&L за период, `inventory.sql` — остатки на дату; запросы выполняются через SQLAlchemy `text()`.

Ключевые инварианты: активная продажа полностью покрыта FIFO-аллокациями; партии не разделяются по площадкам; изменение задним числом пересчитывает весь временной ряд товара; возврат исключается из расчётов и освобождает партии; импорт идемпотентен по внешнему ключу.

## Ответы на задание №3

Подробные ответы по интеграциям, производительности, стабильности, работе с ИИ и самостоятельной постановке задач вынесены в [docs/task-3-answers.md](docs/task-3-answers.md). В README они не дублируются, чтобы не расходиться со спецификацией.

## Ограничения и развитие

Реальные API Ozon/WB и webhook не подключены. Частичные возвраты, дата возврата и история статусов не поддерживаются. Нет налогов, общехозяйственных расходов, Alembic, PostgreSQL-контура, очереди, ручной привязки SKU и закрытия расхождений в UI.

Порядок развития и production-требования описаны в [docs/roadmap.md](docs/roadmap.md). Для перехода на PostgreSQL понадобятся Alembic, блокировки пересчёта по товару, фоновые задания импорта, реальные адаптеры с проверкой подписи webhook и аудит действий.

## Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
