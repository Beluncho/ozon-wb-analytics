from datetime import date

from sqlalchemy import func, select, text

from app.config import SQL_DIR
from app.db import SessionLocal
from app.modules.sales import public_api as sales_api
from app.modules.sales.models import FifoAllocation, Sale
from app.use_cases.operations import update_sale_status
from tests.conftest import login


PERIOD = {"from": "2026-12-01", "to": "2026-12-31"}


def test_reference_summary_and_inventory(client, viewer_headers):
    response = client.get("/api/summary", params=PERIOD, headers=viewer_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["totals"]["revenue"] == "6900.00"
    assert body["totals"]["cogs"] == "4000.00"
    assert body["totals"]["expenses"] == "1290.00"
    assert body["totals"]["profit"] == "1610.00"
    assert body["totals"]["margin"] == 23.3
    assert body["inventory"]["total_value"] == "2800.00"


def test_sale_detail_returns_fifo_allocations(client, operator_headers):
    sales = client.get("/api/sales", params=PERIOD, headers=operator_headers)
    assert sales.status_code == 200
    sale = next(
        item
        for item in sales.json()
        if item["product_name"] == "Товар А"
        and item["marketplace"] == "ozon"
        and item["date"] == "2026-12-05"
    )

    response = client.get(f"/api/sales/{sale['id']}", headers=operator_headers)
    assert response.status_code == 200
    assert [
        (item["purchase_date"], item["qty"], item["cost_per_unit"], item["cost"])
        for item in response.json()["allocations"]
    ] == [
        ("2026-12-01", 1, "800.00", "800.00"),
        ("2026-12-03", 1, "1000.00", "1000.00"),
    ]


def test_sql_reports_return_margin_and_reference_totals():
    session = SessionLocal()
    try:
        params = {"from_date": date(2026, 12, 1), "to_date": date(2026, 12, 31)}
        report_sql = (SQL_DIR / "report.sql").read_text(encoding="utf-8")
        totals_sql = (SQL_DIR / "report_totals.sql").read_text(encoding="utf-8")

        rows = session.execute(text(report_sql), params).mappings().all()
        assert len(rows) == 3
        assert {
            (row["product_name"], row["marketplace"]): float(row["margin_pct"])
            for row in rows
        } == {
            ("Товар А", "ozon"): 21.7,
            ("Товар А", "wb"): 13.3,
            ("Товар Б", "ozon"): 31.7,
        }

        totals = session.execute(text(totals_sql), params).mappings().one()
        assert [
            float(totals[field])
            for field in ("revenue", "cogs", "expenses", "profit", "margin_pct")
        ] == [6900.0, 4000.0, 1290.0, 1610.0, 23.3]

        empty = session.execute(
            text(totals_sql),
            {"from_date": date(2025, 1, 1), "to_date": date(2025, 1, 31)},
        ).mappings().one()
        assert float(empty["revenue"]) == 0.0
        assert float(empty["margin_pct"]) == 0.0
    finally:
        session.close()


def test_period_filter_keeps_earlier_fifo_history(client, viewer_headers):
    response = client.get(
        "/api/summary",
        params={"from": "2026-12-07", "to": "2026-12-07"},
        headers=viewer_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["totals"]["revenue"] == "2400.00"
    assert body["totals"]["cogs"] == "1200.00"
    assert body["totals"]["expenses"] == "440.00"


def test_oversale_is_rejected_without_partial_write(client, operator_headers):
    session = SessionLocal()
    sale_count = session.scalar(select(func.count()).select_from(Sale))
    allocation_count = session.scalar(select(func.count()).select_from(FifoAllocation))
    session.close()

    response = client.post(
        "/api/sales",
        headers=operator_headers,
        json={
            "product_id": 1,
            "marketplace": "ozon",
            "date": "2026-12-20",
            "qty": 2,
            "unit_price": "1500.00",
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "insufficient_stock"

    session = SessionLocal()
    assert session.scalar(select(func.count()).select_from(Sale)) == sale_count
    assert session.scalar(select(func.count()).select_from(FifoAllocation)) == allocation_count
    session.close()


def test_backdated_sale_cannot_break_later_sale(client, operator_headers):
    response = client.post(
        "/api/sales",
        headers=operator_headers,
        json={
            "product_id": 2,
            "marketplace": "ozon",
            "date": "2026-12-05",
            "qty": 4,
            "unit_price": "1200.00",
        },
    )
    assert response.status_code == 409
    details = response.json()["details"]
    assert details["product_id"] == 2
    assert details["date"] == "2026-12-07"


def test_backdated_purchase_changes_subsequent_cogs(client, operator_headers, viewer_headers):
    response = client.post(
        "/api/purchases",
        headers=operator_headers,
        json={
            "product_id": 1,
            "date": "2026-12-02",
            "qty": 1,
            "unit_price": "500.00",
        },
    )
    assert response.status_code == 200
    summary = client.get("/api/summary", params=PERIOD, headers=viewer_headers).json()
    assert summary["totals"]["cogs"] == "3500.00"
    assert summary["totals"]["profit"] == "2110.00"


def test_invalid_money_and_empty_period(client, viewer_headers):
    invalid = client.get(
        "/api/summary",
        params={"from": "2026-13-01", "to": "2026-12-31"},
        headers=viewer_headers,
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "validation_error"

    empty = client.get(
        "/api/summary",
        params={"from": "2025-01-01", "to": "2025-01-31"},
        headers=viewer_headers,
    ).json()
    assert empty["totals"]["revenue"] == "0.00"
    assert empty["by_product"] == []
    assert empty["inventory"]["total_value"] == "0.00"


def test_roles_are_enforced_by_backend(client, viewer_headers, operator_headers, admin_headers):
    forbidden = client.post(
        "/api/purchases",
        headers=viewer_headers,
        json={"product_id": 1, "date": "2026-12-10", "qty": 1, "unit_price": "100.00"},
    )
    assert forbidden.status_code == 403
    assert client.get("/api/sync/logs", headers=operator_headers).status_code == 403
    assert client.get("/api/sync/logs", headers=admin_headers).status_code == 200
    assert client.get("/api/summary", headers=viewer_headers).status_code == 200
    assert client.get("/api/auth/me", headers=viewer_headers).json()["role"] == "viewer"


def test_returnable_and_returned_statuses_recalculate_fifo(client, viewer_headers):
    session = SessionLocal()
    sale = sales_api.find_by_source_external(session, "wb", "wb-sale-a-1")
    update_sale_status(session, sale.id, "returned")
    returned = client.get("/api/summary", params=PERIOD, headers=viewer_headers).json()
    assert returned["totals"]["revenue"] == "5400.00"
    assert returned["totals"]["cogs"] == "3000.00"
    assert returned["totals"]["expenses"] == "990.00"
    assert returned["totals"]["profit"] == "1410.00"
    assert sales_api.get_sale(session, sale.id).allocations == []

    update_sale_status(session, sale.id, "sold_returnable")
    restored = client.get("/api/summary", params=PERIOD, headers=viewer_headers).json()
    assert restored["totals"]["revenue"] == "6900.00"
    assert restored["totals"]["cogs"] == "4000.00"
    assert len(sales_api.get_sale(session, sale.id).allocations) == 1
    session.close()
