from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.db import SessionLocal
from app.modules.expenses.models import Expense
from app.modules.imports import service as import_service
from app.modules.imports.adapters.base import MarketplaceExpenseDTO, MarketplaceSaleDTO
from app.modules.imports.models import Discrepancy, SyncRun, SyncWatermark, UnrecognizedSku
from app.modules.sales.models import Sale
from app.shared.errors import AppError


PERIOD = {"from": "2026-12-01", "to": "2026-12-31"}


def _counts():
    session = SessionLocal()
    values = {
        "sales": session.scalar(select(func.count()).select_from(Sale)),
        "expenses": session.scalar(select(func.count()).select_from(Expense)),
        "unknown": session.scalar(select(func.count()).select_from(UnrecognizedSku)),
        "runs": session.scalar(select(func.count()).select_from(SyncRun)),
        "watermarks": session.scalar(select(func.count()).select_from(SyncWatermark)),
    }
    session.close()
    return values


def test_import_is_idempotent_and_unrecognized_does_not_change_totals(
    client, operator_headers, viewer_headers
):
    before = _counts()
    first = client.post("/api/import", headers=operator_headers, json={"source": "all"})
    assert first.status_code == 200
    assert len(first.json()["runs"]) == 2
    after_first = _counts()
    assert after_first["sales"] == before["sales"]
    assert after_first["expenses"] == before["expenses"]
    assert after_first["unknown"] == before["unknown"] == 1
    assert after_first["watermarks"] == 4

    second = client.post("/api/import", headers=operator_headers)
    assert second.status_code == 200
    after_second = _counts()
    assert after_second["sales"] == after_first["sales"]
    assert after_second["expenses"] == after_first["expenses"]

    summary = client.get("/api/summary", params=PERIOD, headers=viewer_headers).json()
    assert summary["totals"]["revenue"] == "6900.00"
    status = client.get("/api/sync/status", headers=operator_headers).json()
    assert status["unrecognized_skus"][0]["external_sku"] == "OZ-UNKNOWN-999"


def test_import_error_keeps_watermark_and_records_failed_run(monkeypatch, tmp_path):
    database = SessionLocal()
    source = import_service.get_source("ozon")
    source.fetch_sales = lambda since: []
    source.fetch_expenses = lambda since: []
    database.commit()

    original = import_service.get_source
    monkeypatch.setattr(import_service, "get_source", lambda name: source)
    run_import = import_service.run_import

    from app.shared.schemas import ExpenseInput

    def broken_apply(session, source_name, update_watermarks=True):
        import_service._add_discrepancy(
            session,
            source_name,
            None,
            "temporary",
            "ok",
            "broken",
        )
        session.flush()
        raise AppError("import_conflict", "Тестовый конфликт", 409, {"external_id": "x"})

    monkeypatch.setattr(import_service, "apply_source", broken_apply)
    try:
        run_import(database, "ozon")
    except AppError as error:
        assert error.details["run_id"] > 0
    else:
        raise AssertionError("Импорт должен завершиться ошибкой")

    database.expire_all()
    assert database.scalar(select(func.count()).select_from(SyncWatermark)) == 0
    failed = database.scalars(select(SyncRun).where(SyncRun.status == "failed")).all()
    assert len(failed) == 1
    assert failed[0].error_message == "Тестовый конфликт"
    assert failed[0].rows_discrepancies == 0
    discrepancies = database.scalars(select(Discrepancy)).all()
    conflict = next(item for item in discrepancies if item.field == "import_conflict")
    assert conflict.severity == "error"
    database.close()


def test_import_expense_conflict_fails_batch_with_error_discrepancy(monkeypatch):
    class ConflictingExpenseSource:
        source = "ozon"

        def fetch_sales(self, since=None):
            return []

        def fetch_expenses(self, since=None):
            return [
                MarketplaceExpenseDTO(
                    external_sale_id="ozon-sale-a-1",
                    commission=Decimal("300.00"),
                    logistics=Decimal("100.00"),
                    advertising=Decimal("150.00"),
                    raw_payload={"commission": "300.00"},
                ),
                MarketplaceExpenseDTO(
                    external_sale_id="ozon-sale-a-1",
                    commission=Decimal("400.00"),
                    logistics=Decimal("100.00"),
                    advertising=Decimal("150.00"),
                    raw_payload={"commission": "400.00"},
                ),
            ]

    monkeypatch.setattr(import_service, "get_source", lambda name: ConflictingExpenseSource())
    before = _counts()
    session = SessionLocal()
    try:
        try:
            import_service.run_import(session, "ozon")
        except AppError as error:
            assert error.code == "import_conflict"
            assert error.details["external_id"] == "ozon-sale-a-1"
        else:
            raise AssertionError("Импорт должен завершиться конфликтом расходов")
    finally:
        session.close()

    after = _counts()
    assert after["sales"] == before["sales"]
    assert after["expenses"] == before["expenses"]
    assert after["watermarks"] == before["watermarks"]

    database = SessionLocal()
    failed = database.scalars(select(SyncRun).where(SyncRun.status == "failed")).all()
    assert len(failed) == 1
    assert failed[0].rows_discrepancies == 0
    conflict = database.scalar(select(Discrepancy).where(Discrepancy.field == "import_conflict"))
    assert conflict is not None
    assert conflict.external_id == "ozon-sale-a-1"
    assert conflict.severity == "error"
    database.close()


def test_import_unmatched_expense_is_warning_and_does_not_fail(monkeypatch):
    class UnmatchedExpenseSource:
        source = "ozon"

        def fetch_sales(self, since=None):
            return []

        def fetch_expenses(self, since=None):
            return [
                MarketplaceExpenseDTO(
                    external_sale_id="missing-sale",
                    commission=Decimal("10.00"),
                    logistics=Decimal("0.00"),
                    advertising=Decimal("0.00"),
                    raw_payload={"external_sale_id": "missing-sale"},
                )
            ]

    monkeypatch.setattr(import_service, "get_source", lambda name: UnmatchedExpenseSource())
    before = _counts()
    session = SessionLocal()
    try:
        result = import_service.run_import(session, "ozon")
        assert result[0]["status"] == "success"
        assert result[0]["rows_discrepancies"] == 1
        discrepancy = session.scalar(
            select(Discrepancy).where(Discrepancy.field == "expense_mapping")
        )
        assert discrepancy is not None
        assert discrepancy.severity == "warning"
        assert discrepancy.external_id == "missing-sale"
    finally:
        session.close()

    assert _counts()["watermarks"] == before["watermarks"] + 2


def test_import_updates_backdated_sale_without_duplicate(monkeypatch):
    class ChangedSource:
        source = "ozon"

        def fetch_sales(self, since=None):
            payload = {
                "external_id": "ozon-sale-a-1",
                "external_sku": "OZ-A-001",
                "date": "2026-12-04",
                "qty": 1,
                "unit_price": "1500.00",
            }
            return [
                MarketplaceSaleDTO(
                    external_id=payload["external_id"],
                    external_sku=payload["external_sku"],
                    date=date(2026, 12, 4),
                    qty=1,
                    unit_price=Decimal("1500.00"),
                    status="sold_final",
                    marketplace="ozon",
                    raw_payload=payload,
                )
            ]

        def fetch_expenses(self, since=None):
            payload = {
                "external_sale_id": "ozon-sale-a-1",
                "commission": "300.00",
                "logistics": "100.00",
                "advertising": "150.00",
            }
            return [
                MarketplaceExpenseDTO(
                    external_sale_id=payload["external_sale_id"],
                    commission=Decimal("300.00"),
                    logistics=Decimal("100.00"),
                    advertising=Decimal("150.00"),
                    raw_payload=payload,
                )
            ]

    monkeypatch.setattr(import_service, "get_source", lambda name: ChangedSource())
    before = _counts()
    session = SessionLocal()
    result = import_service.run_import(session, "ozon")
    assert result[0]["status"] == "success"
    assert _counts()["sales"] == before["sales"]
    assert _counts()["expenses"] == before["expenses"]

    from app.modules.analytics import public_api as analytics_api

    summary = analytics_api.get_summary(session, date(2026, 12, 1), date(2026, 12, 31))
    assert summary["totals"]["revenue"] == "5400.00"
    assert summary["totals"]["cogs"] == "3000.00"
    sale = session.scalar(select(Sale).where(Sale.external_id == "ozon-sale-a-1"))
    assert sale.qty == 1
    session.close()
