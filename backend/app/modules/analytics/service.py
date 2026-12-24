from datetime import date
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import SQL_DIR
from app.modules.expenses import public_api as expenses_api
from app.modules.products import public_api as products_api
from app.modules.purchases import public_api as purchases_api
from app.modules.sales import public_api as sales_api
from app.shared.errors import AppError
from app.shared.money import ZERO, margin, money, money_str, to_decimal


def _run_sql(session: Session, name: str, params: Dict[str, Any]):
    sql = (SQL_DIR / name).read_text(encoding="utf-8")
    return session.execute(text(sql), params).mappings().all()


def _empty_totals() -> Dict[str, Any]:
    return {"revenue": ZERO, "cogs": ZERO, "expenses": ZERO, "profit": ZERO}


def _finish_metric(item: Dict[str, Any]) -> Dict[str, Any]:
    revenue = money(item.get("revenue", 0))
    cogs = money(item.get("cogs", 0))
    expenses = money(item.get("expenses", 0))
    profit = money(item.get("profit", revenue - cogs - expenses))
    return {
        **{key: value for key, value in item.items() if key not in {"revenue", "cogs", "expenses", "profit"}},
        "revenue": money_str(revenue),
        "cogs": money_str(cogs),
        "expenses": money_str(expenses),
        "profit": money_str(profit),
        "margin": margin(profit, revenue),
    }


def _report_rows(session: Session, from_date: date, to_date: date) -> List[Dict[str, Any]]:
    rows = _run_sql(session, "report.sql", {"from_date": from_date, "to_date": to_date})
    return [
        {
            "product_id": row["product_id"],
            "product_name": row["product_name"],
            "marketplace": row["marketplace"],
            "qty_sold": int(row["qty_sold"] or 0),
            "revenue": to_decimal(row["revenue"] or 0),
            "cogs": to_decimal(row["cogs"] or 0),
            "expenses": to_decimal(row["expenses"] or 0),
            "profit": to_decimal(row["profit"] or 0),
        }
        for row in rows
    ]


def _report_totals(session: Session, from_date: date, to_date: date) -> Dict[str, Any]:
    rows = _run_sql(
        session,
        "report_totals.sql",
        {"from_date": from_date, "to_date": to_date},
    )
    if not rows:
        return _empty_totals()
    row = rows[0]
    return {
        "revenue": to_decimal(row["revenue"] or 0),
        "cogs": to_decimal(row["cogs"] or 0),
        "expenses": to_decimal(row["expenses"] or 0),
        "profit": to_decimal(row["profit"] or 0),
    }


def _aggregate(rows: List[Dict[str, Any]], key_fields):
    groups: Dict[tuple, Dict[str, Any]] = {}
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        group = groups.setdefault(
            key,
            {
                **{field: row[field] for field in key_fields},
                "qty_sold": 0,
                "revenue": ZERO,
                "cogs": ZERO,
                "expenses": ZERO,
                "profit": ZERO,
            },
        )
        group["qty_sold"] += row["qty_sold"]
        for field in ("revenue", "cogs", "expenses", "profit"):
            group[field] += row[field]
    return list(groups.values())


def _inventory_batches(session: Session, as_of: date) -> List[Dict[str, Any]]:
    rows = _run_sql(session, "inventory.sql", {"as_of": as_of})
    return [
        {
            "product_id": row["product_id"],
            "product_name": row["product_name"],
            "purchase_id": row["purchase_id"],
            "purchase_date": row["purchase_date"].isoformat()
            if hasattr(row["purchase_date"], "isoformat")
            else str(row["purchase_date"]),
            "unit_price": money_str(row["unit_price"]),
            "remaining_qty": int(row["remaining_qty"]),
            "remaining_value": money_str(row["remaining_value"]),
        }
        for row in rows
    ]


def _inventory_summary(batches: List[Dict[str, Any]]) -> Dict[str, Any]:
    groups: Dict[int, Dict[str, Any]] = {}
    for batch in batches:
        group = groups.setdefault(
            batch["product_id"],
            {
                "product_id": batch["product_id"],
                "product_name": batch["product_name"],
                "qty": 0,
                "value": ZERO,
            },
        )
        group["qty"] += batch["remaining_qty"]
        group["value"] += to_decimal(batch["remaining_value"])
    items = []
    for group in groups.values():
        average = group["value"] / group["qty"] if group["qty"] else ZERO
        items.append(
            {
                "product_id": group["product_id"],
                "product_name": group["product_name"],
                "qty": group["qty"],
                "value": money_str(group["value"]),
                "average_purchase_price": money_str(average),
            }
        )
    items.sort(key=lambda item: to_decimal(item["value"]), reverse=True)
    return {
        "total_value": money_str(sum((to_decimal(item["value"]) for item in items), ZERO)),
        "items": items,
    }


def _expense_breakdown(session: Session, from_date: date, to_date: date) -> Dict[str, Any]:
    rows = _run_sql(
        session,
        "expenses.sql",
        {"from_date": from_date, "to_date": to_date},
    )
    items = []
    totals = {"commission": ZERO, "logistics": ZERO, "advertising": ZERO, "total": ZERO}
    for row in rows:
        item = {
            "product_id": row["product_id"],
            "product_name": row["product_name"],
            "marketplace": row["marketplace"],
            "commission": money(row["commission"] or 0),
            "logistics": money(row["logistics"] or 0),
            "advertising": money(row["advertising"] or 0),
            "total": money(row["total"] or 0),
        }
        for field in totals:
            totals[field] += item[field]
        items.append(
            {
                **item,
                "commission": money_str(item["commission"]),
                "logistics": money_str(item["logistics"]),
                "advertising": money_str(item["advertising"]),
                "total": money_str(item["total"]),
            }
        )
    items.sort(key=lambda item: to_decimal(item["total"]), reverse=True)
    return {
        **{key: money_str(value) for key, value in totals.items()},
        "items": items,
    }


def get_summary(session: Session, from_date: date, to_date: date) -> Dict[str, Any]:
    rows = _report_rows(session, from_date, to_date)
    totals = _report_totals(session, from_date, to_date)
    batches = _inventory_batches(session, to_date)
    return {
        "period": {"from": from_date.isoformat(), "to": to_date.isoformat()},
        "totals": _finish_metric(totals),
        "by_product": [
            _finish_metric(item)
            for item in sorted(
                _aggregate(rows, ("product_id", "product_name")),
                key=lambda item: item["profit"],
                reverse=True,
            )
        ],
        "by_marketplace": [
            _finish_metric(item)
            for item in sorted(
                _aggregate(rows, ("marketplace",)),
                key=lambda item: item["revenue"],
                reverse=True,
            )
        ],
        "by_product_marketplace": [
            _finish_metric(item)
            for item in sorted(rows, key=lambda item: item["profit"], reverse=True)
        ],
        "expenses": _expense_breakdown(session, from_date, to_date),
        "inventory": _inventory_summary(batches),
    }


def get_inventory(session: Session, as_of: date) -> Dict[str, Any]:
    batches = _inventory_batches(session, as_of)
    return {"batches": batches, **_inventory_summary(batches)}


def _sale_view(session: Session, sale, purchases_by_id: Dict[int, Any]) -> Dict[str, Any]:
    active = sale.status != "returned"
    revenue = money(sale.qty * sale.unit_price) if active else ZERO
    cogs = (
        money(sum((item.qty * item.cost_per_unit for item in sale.allocations), ZERO))
        if active
        else ZERO
    )
    expense = expenses_api.get_expense_for_sale(session, sale.id)
    expenses = expense.total if expense is not None and active else ZERO
    profit = money(revenue - cogs - expenses)
    return {
        "id": sale.id,
        "product_id": sale.product_id,
        "marketplace": sale.marketplace,
        "date": sale.date.isoformat(),
        "qty": sale.qty,
        "unit_price": money_str(sale.unit_price),
        "revenue": money_str(revenue),
        "status": sale.status,
        "cogs": money_str(cogs),
        "expenses": money_str(expenses),
        "profit": money_str(profit),
        "margin": margin(profit, revenue),
        "source": sale.source,
        "external_id": sale.external_id,
        "allocations": [
            {
                "purchase_id": item.purchase_id,
                "purchase_date": purchases_by_id[item.purchase_id].date.isoformat()
                if item.purchase_id in purchases_by_id
                else None,
                "qty": item.qty,
                "cost_per_unit": money_str(item.cost_per_unit),
                "cost": money_str(item.qty * item.cost_per_unit),
            }
            for item in sale.allocations
        ],
        "expense_record": (
            {
                "commission": money_str(expense.commission),
                "logistics": money_str(expense.logistics),
                "advertising": money_str(expense.advertising),
                "total": money_str(expense.total),
            }
            if expense is not None
            else None
        ),
    }


def get_sales_table(
    session: Session,
    from_date: date,
    to_date: date,
    marketplace: str = None,
) -> List[Dict[str, Any]]:
    sales = sales_api.list_sales(session, from_date, to_date, marketplace)
    product_ids = {sale.product_id for sale in sales}
    purchases_by_id = {}
    for product_id in product_ids:
        for purchase in purchases_api.list_purchases(session, product_id=product_id):
            purchases_by_id[purchase.id] = purchase
    products = {product.id: product for product in products_api.list_products(session)}
    result = []
    for sale in sales:
        item = _sale_view(session, sale, purchases_by_id)
        product = products.get(sale.product_id)
        item["product_name"] = product.name if product else ""
        result.append(item)
    return result


def get_sale_details(session: Session, sale_id: int) -> Dict[str, Any]:
    sale = sales_api.get_sale(session, sale_id)
    purchases_by_id = {
        purchase.id: purchase
        for purchase in purchases_api.list_purchases(session, product_id=sale.product_id)
    }
    product = products_api.get_product(session, sale.product_id)
    item = _sale_view(session, sale, purchases_by_id)
    item["product_name"] = product.name
    return item


def get_product_details(
    session: Session, product_id: int, from_date: date, to_date: date
) -> Dict[str, Any]:
    product = products_api.get_product(session, product_id)
    summary = get_summary(session, from_date, to_date)
    product_kpi = next(
        (item for item in summary["by_product"] if item["product_id"] == product_id),
        _finish_metric({"product_id": product_id, "product_name": product.name, "qty_sold": 0}),
    )
    all_purchases = purchases_api.list_purchases(session, product_id=product_id)
    purchases_by_id = {item.id: item for item in all_purchases}
    sales = sales_api.list_sales(session, from_date, to_date, product_id=product_id)
    sales_view = [_sale_view(session, sale, purchases_by_id) for sale in sales]
    batches = [item for item in get_inventory(session, to_date)["batches"] if item["product_id"] == product_id]
    return {
        "product": {
            "id": product.id,
            "sku": product.sku,
            "name": product.name,
            "listings": [
                {
                    "marketplace": item.marketplace,
                    "external_sku": item.external_sku,
                    "external_product_id": item.external_product_id,
                }
                for item in product.listings
            ],
        },
        "kpi": product_kpi,
        "by_marketplace": [
            item for item in summary["by_product_marketplace"] if item["product_id"] == product_id
        ],
        "sales": sales_view,
        "purchases": [
            {
                "id": item.id,
                "date": item.date.isoformat(),
                "qty": item.qty,
                "unit_price": money_str(item.unit_price),
                "total": money_str(item.qty * item.unit_price),
            }
            for item in purchases_api.list_purchases(
                session, from_date, to_date, product_id=product_id
            )
        ],
        "inventory_batches": batches,
    }
