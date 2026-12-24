from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.bootstrap import init_db
from app.db import SessionLocal
from app.modules.auth import public_api as auth_api
from app.modules.imports import public_api as imports_api
from app.modules.products import public_api as products_api
from app.modules.purchases import public_api as purchases_api
from app.modules.purchases.models import Purchase
from app.shared.schemas import PurchaseInput


def _ensure_product(session, sku: str, name: str):
    existing = next(
        (item for item in products_api.list_products(session) if item.sku == sku),
        None,
    )
    return existing or products_api.create_product(session, sku, name)


def _ensure_listing(session, product, marketplace: str, external_sku: str):
    if any(
        item.marketplace == marketplace and item.external_sku == external_sku
        for item in product.listings
    ):
        return
    products_api.create_listing(session, product.id, marketplace, external_sku)


def _ensure_purchase(session, product_id: int, purchase_date, qty: int, price: str):
    row = session.scalar(
        select(Purchase).where(
            Purchase.product_id == product_id,
            Purchase.date == purchase_date,
            Purchase.qty == qty,
            Purchase.unit_price == Decimal(price),
        )
    )
    if row is None:
        purchases_api.create_purchase(
            session,
            PurchaseInput(
                product_id=product_id,
                date=purchase_date,
                qty=qty,
                unit_price=price,
            ),
        )


def seed() -> None:
    init_db()
    session = SessionLocal()
    try:
        product_a = _ensure_product(session, "A-001", "Товар А")
        product_b = _ensure_product(session, "B-001", "Товар Б")
        _ensure_listing(session, product_a, "ozon", "OZ-A-001")
        _ensure_listing(session, product_a, "wb", "WB-A-001")
        _ensure_listing(session, product_b, "ozon", "OZ-B-001")
        session.flush()

        _ensure_purchase(session, product_a.id, date(2026, 12, 1), 1, "800.00")
        _ensure_purchase(session, product_a.id, date(2026, 12, 3), 3, "1000.00")
        _ensure_purchase(session, product_b.id, date(2026, 12, 4), 5, "600.00")

        auth_api.create_user_if_missing(session, "viewer", "viewer123", "viewer")
        auth_api.create_user_if_missing(session, "operator", "operator123", "operator")
        auth_api.create_user_if_missing(session, "admin", "admin123", "admin")

        imports_api.run_import(session, "all", record_run=False)
        session.commit()
        print("Seed завершён: эталонные данные готовы.")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed()
