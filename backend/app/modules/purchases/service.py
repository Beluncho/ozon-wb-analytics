from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.products import public_api as products_api
from app.modules.purchases.models import Purchase
from app.shared.fifo import PurchaseLot
from app.shared.money import money
from app.shared.schemas import PurchaseInput


@dataclass(frozen=True)
class PurchaseDTO:
    id: int
    product_id: int
    date: date
    qty: int
    unit_price: Decimal
    created_at: datetime


def _to_dto(row: Purchase) -> PurchaseDTO:
    return PurchaseDTO(
        id=row.id,
        product_id=row.product_id,
        date=row.date,
        qty=row.qty,
        unit_price=money(row.unit_price),
        created_at=row.created_at,
    )


def list_purchases(
    session: Session,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    product_id: Optional[int] = None,
) -> List[PurchaseDTO]:
    query = select(Purchase).order_by(Purchase.date, Purchase.id)
    if from_date is not None:
        query = query.where(Purchase.date >= from_date)
    if to_date is not None:
        query = query.where(Purchase.date <= to_date)
    if product_id is not None:
        query = query.where(Purchase.product_id == product_id)
    return [_to_dto(row) for row in session.scalars(query).all()]


def create_purchase(session: Session, data: PurchaseInput) -> PurchaseDTO:
    products_api.get_product(session, data.product_id)
    row = Purchase(
        product_id=data.product_id,
        date=data.date,
        qty=data.qty,
        unit_price=money(data.unit_price),
    )
    session.add(row)
    session.flush()
    return _to_dto(row)


def list_fifo_lots(session: Session, product_id: int) -> List[PurchaseLot]:
    rows = session.scalars(
        select(Purchase)
        .where(Purchase.product_id == product_id)
        .order_by(Purchase.date, Purchase.id)
    ).all()
    return [
        PurchaseLot(
            id=row.id,
            date=row.date,
            qty=row.qty,
            unit_price=money(row.unit_price),
        )
        for row in rows
    ]
