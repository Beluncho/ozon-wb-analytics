import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import MOCK_DIR
from app.modules.expenses import public_api as expenses_api
from app.modules.imports.adapters.base import (
    MarketplaceExpenseDTO,
    MarketplaceSaleDTO,
)
from app.modules.imports.adapters.json_file import JsonFileSource
from app.modules.imports.models import (
    Discrepancy,
    SyncRun,
    SyncWatermark,
    UnrecognizedSku,
)
from app.modules.products import public_api as products_api
from app.modules.sales import public_api as sales_api
from app.shared.errors import AppError
from app.shared.schemas import ExpenseInput
from app.use_cases.fifo import recalculate_product


SOURCE_FILES = {
    "ozon": MOCK_DIR / "ozon_postings.json",
    "wb": MOCK_DIR / "wb_report.json",
}


@dataclass
class ImportCounters:
    rows_received: int = 0
    rows_upserted: int = 0
    rows_unrecognized: int = 0
    rows_discrepancies: int = 0


def get_source(source: str):
    if source not in SOURCE_FILES:
        raise AppError("validation_error", "Неизвестный источник импорта", 422)
    return JsonFileSource(source, SOURCE_FILES[source])


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _sale_identity(item: MarketplaceSaleDTO) -> tuple:
    return (
        item.external_sku,
        item.date.isoformat(),
        item.qty,
        item.unit_price,
        item.status,
        item.marketplace,
    )


def _expense_identity(item: MarketplaceExpenseDTO) -> tuple:
    return (item.commission, item.logistics, item.advertising)


def _find_duplicate_conflicts(items, key_name, identity):
    grouped: Dict[str, List[Any]] = {}
    for item in items:
        grouped.setdefault(getattr(item, key_name), []).append(item)
    return {
        key: values
        for key, values in grouped.items()
        if len({identity(value) for value in values}) > 1
    }


def _upsert_unrecognized(
    session: Session, source: str, item: MarketplaceSaleDTO
) -> None:
    now = datetime.now(timezone.utc)
    row = session.scalar(
        select(UnrecognizedSku).where(
            UnrecognizedSku.source == source,
            UnrecognizedSku.external_sku == item.external_sku,
        )
    )
    if row is None:
        session.add(
            UnrecognizedSku(
                source=source,
                external_sku=item.external_sku,
                raw_payload=_json(item.raw_payload),
                first_seen_at=now,
                last_seen_at=now,
            )
        )
    else:
        row.raw_payload = _json(item.raw_payload)
        row.last_seen_at = now


def _add_discrepancy(
    session: Session,
    source: str,
    external_id: Optional[str],
    field: str,
    expected: str,
    actual: str,
    severity: str = "warning",
) -> None:
    row = session.scalar(
        select(Discrepancy).where(
            Discrepancy.source == source,
            Discrepancy.external_id == external_id,
            Discrepancy.field == field,
            Discrepancy.resolved.is_(False),
        )
    )
    if row is None:
        session.add(
            Discrepancy(
                source=source,
                external_id=external_id,
                field=field,
                expected_value=expected,
                actual_value=actual,
                severity=severity,
            )
        )
    else:
        row.expected_value = expected
        row.actual_value = actual
        row.severity = severity


def _upsert_watermark(session: Session, source: str, dataset: str, now: datetime) -> None:
    row = session.scalar(
        select(SyncWatermark).where(
            SyncWatermark.source == source,
            SyncWatermark.dataset == dataset,
        )
    )
    if row is None:
        session.add(
            SyncWatermark(
                source=source,
                dataset=dataset,
                last_success_at=now,
                overlap_days=3,
                updated_at=now,
            )
        )
    else:
        row.last_success_at = now
        row.updated_at = now


def apply_source(
    session: Session,
    source_name: str,
    update_watermarks: bool = True,
) -> ImportCounters:
    source = get_source(source_name)
    sales = source.fetch_sales(None)
    expense_rows = source.fetch_expenses(None)
    counters = ImportCounters(rows_received=len(sales) + len(expense_rows))

    sale_conflicts = _find_duplicate_conflicts(sales, "external_id", _sale_identity)
    if sale_conflicts:
        key, values = next(iter(sale_conflicts.items()))
        raise AppError(
            "import_conflict",
            f"Конфликт строк продажи {key} в одном батче",
            409,
            {
                "source": source_name,
                "external_id": key,
                "expected": _json(values[0].raw_payload),
                "actual": _json(values[1].raw_payload),
            },
        )

    expense_conflicts = _find_duplicate_conflicts(
        expense_rows, "external_sale_id", _expense_identity
    )
    if expense_conflicts:
        key, values = next(iter(expense_conflicts.items()))
        raise AppError(
            "import_conflict",
            f"Конфликт расходов продажи {key} в одном батче",
            409,
            {
                "source": source_name,
                "external_id": key,
                "expected": _json(values[0].raw_payload),
                "actual": _json(values[1].raw_payload),
            },
        )

    sale_ids: Dict[str, int] = {}
    affected_products = set()
    for item in sales:
        product = products_api.find_by_marketplace_sku(
            session, source_name, item.external_sku
        )
        if product is None:
            _upsert_unrecognized(session, source_name, item)
            counters.rows_unrecognized += 1
            continue
        sale, previous_product_id = sales_api.upsert_imported_sale(
            session,
            source=source_name,
            external_id=item.external_id,
            product_id=product.id,
            marketplace=item.marketplace,
            sale_date=item.date,
            qty=item.qty,
            unit_price=item.unit_price,
            status=item.status,
        )
        sale_ids[item.external_id] = sale.id
        affected_products.add(product.id)
        if previous_product_id is not None:
            affected_products.add(previous_product_id)
        counters.rows_upserted += 1

    for item in expense_rows:
        sale_id = sale_ids.get(item.external_sale_id)
        if sale_id is None:
            sale = sales_api.find_by_source_external(
                session, source_name, item.external_sale_id
            )
            sale_id = sale.id if sale is not None else None
        if sale_id is None:
            _add_discrepancy(
                session,
                source_name,
                item.external_sale_id,
                "expense_mapping",
                "sale exists",
                _json(item.raw_payload),
                "warning",
            )
            counters.rows_discrepancies += 1
            continue
        expenses_api.upsert_expense(
            session,
            sale_id,
            ExpenseInput(
                commission=str(item.commission),
                logistics=str(item.logistics),
                advertising=str(item.advertising),
            ),
            source=source_name,
            external_id=item.external_sale_id,
        )
        counters.rows_upserted += 1

    session.flush()
    for product_id in sorted(affected_products):
        recalculate_product(session, product_id)

    if update_watermarks:
        now = datetime.now(timezone.utc)
        _upsert_watermark(session, source_name, "sales", now)
        _upsert_watermark(session, source_name, "expenses", now)
    session.flush()
    return counters


def _finish_run(session: Session, run_id: int, counters: ImportCounters) -> None:
    run = session.get(SyncRun, run_id)
    if run is None:
        return
    run.status = "success"
    run.finished_at = datetime.now(timezone.utc)
    run.rows_received = counters.rows_received
    run.rows_upserted = counters.rows_upserted
    run.rows_unrecognized = counters.rows_unrecognized
    run.rows_discrepancies = counters.rows_discrepancies
    session.commit()


def _fail_run(
    session: Session,
    run_id: int,
    source: str,
    error: Exception,
) -> None:
    run = session.get(SyncRun, run_id)
    if run is None:
        return
    run.status = "failed"
    run.finished_at = datetime.now(timezone.utc)
    run.error_message = getattr(error, "message", str(error))
    if isinstance(error, AppError) and error.code == "import_conflict":
        _add_discrepancy(
            session,
            source,
            error.details.get("external_id"),
            "import_conflict",
            str(error.details.get("expected", "")),
            str(error.details.get("actual", "")),
            "error",
        )
    session.commit()


def _run_with_log(session: Session, source_name: str) -> Dict[str, Any]:
    run = SyncRun(source=source_name, dataset="all", status="running")
    session.add(run)
    session.commit()
    run_id = run.id
    try:
        counters = apply_source(session, source_name, update_watermarks=True)
        session.commit()
    except Exception as exc:
        session.rollback()
        _fail_run(session, run_id, source_name, exc)
        if isinstance(exc, AppError):
            details = dict(exc.details)
            details["run_id"] = run_id
            raise AppError(exc.code, exc.message, exc.status_code, details) from exc
        raise AppError(
            "import_failed",
            "Не удалось выполнить импорт",
            422,
            {"run_id": run_id, "reason": str(exc)},
        ) from exc
    _finish_run(session, run_id, counters)
    return {
        "run_id": run_id,
        "source": source_name,
        "status": "success",
        "rows_received": counters.rows_received,
        "rows_upserted": counters.rows_upserted,
        "rows_unrecognized": counters.rows_unrecognized,
        "rows_discrepancies": counters.rows_discrepancies,
    }


def run_import(session: Session, source_name: str, record_run: bool = True):
    sources = ["ozon", "wb"] if source_name == "all" else [source_name]
    if not record_run:
        return [apply_source(session, source, update_watermarks=False) for source in sources]
    results = []
    for source in sources:
        results.append(_run_with_log(session, source))
    return results


def _iso(value) -> Optional[str]:
    return value.isoformat() if value is not None else None


def get_sync_status(session: Session) -> Dict[str, Any]:
    watermarks = session.scalars(
        select(SyncWatermark).order_by(SyncWatermark.source, SyncWatermark.dataset)
    ).all()
    last_runs = session.scalars(
        select(SyncRun).order_by(SyncRun.started_at.desc(), SyncRun.id.desc()).limit(10)
    ).all()
    unrecognized = session.scalars(
        select(UnrecognizedSku).order_by(UnrecognizedSku.last_seen_at.desc())
    ).all()
    discrepancies = session.scalars(
        select(Discrepancy).order_by(Discrepancy.created_at.desc())
    ).all()
    return {
        "last_runs": [
            {
                "id": run.id,
                "source": run.source,
                "dataset": run.dataset,
                "started_at": _iso(run.started_at),
                "finished_at": _iso(run.finished_at),
                "status": run.status,
                "rows_received": run.rows_received,
                "rows_upserted": run.rows_upserted,
                "rows_unrecognized": run.rows_unrecognized,
                "rows_discrepancies": run.rows_discrepancies,
                "error_message": run.error_message,
            }
            for run in last_runs
        ],
        "watermarks": [
            {
                "source": item.source,
                "dataset": item.dataset,
                "last_success_at": _iso(item.last_success_at),
                "overlap_days": item.overlap_days,
            }
            for item in watermarks
        ],
        "unrecognized_skus": [
            {
                "source": item.source,
                "external_sku": item.external_sku,
                "first_seen_at": _iso(item.first_seen_at),
                "last_seen_at": _iso(item.last_seen_at),
                "raw_payload": item.raw_payload,
            }
            for item in unrecognized
        ],
        "discrepancies": [
            {
                "id": item.id,
                "sale_id": item.sale_id,
                "source": item.source,
                "external_id": item.external_id,
                "field": item.field,
                "expected_value": item.expected_value,
                "actual_value": item.actual_value,
                "severity": item.severity,
                "resolved": item.resolved,
                "created_at": _iso(item.created_at),
            }
            for item in discrepancies
        ],
    }


def get_sync_logs(session: Session, limit: int = 50) -> List[Dict[str, Any]]:
    runs = session.scalars(
        select(SyncRun).order_by(SyncRun.started_at.desc(), SyncRun.id.desc()).limit(limit)
    ).all()
    return [
        {
            "id": run.id,
            "source": run.source,
            "dataset": run.dataset,
            "started_at": _iso(run.started_at),
            "finished_at": _iso(run.finished_at),
            "status": run.status,
            "rows_received": run.rows_received,
            "rows_upserted": run.rows_upserted,
            "rows_unrecognized": run.rows_unrecognized,
            "rows_discrepancies": run.rows_discrepancies,
            "error_message": run.error_message,
        }
        for run in runs
    ]


def get_data_quality(session: Session) -> Dict[str, Any]:
    status = get_sync_status(session)
    open_count = sum(1 for item in status["discrepancies"] if not item["resolved"])
    closed_count = sum(1 for item in status["discrepancies"] if item["resolved"])
    return {
        "unrecognized_count": len(status["unrecognized_skus"]),
        "open_discrepancies": open_count,
        "resolved_discrepancies": closed_count,
        "watermarks": status["watermarks"],
        "issues": status["unrecognized_skus"] + status["discrepancies"],
    }
