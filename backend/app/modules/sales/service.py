from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Iterable, List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.products import public_api as products_api
from app.modules.sales.models import FifoAllocation, Sale
from app.shared.errors import AppError, InsufficientStock
from app.shared.fifo import PurchaseLot, SaleItem, calculate_fifo
from app.shared.money import money
from app.shared.schemas import SaleInput


@dataclass(frozen=True)
class AllocationDTO:
    purchase_id: int
    qty: int
    cost_per_unit: Decimal


@dataclass(frozen=True)
class SaleDTO:
    id: int
    product_id: int
    marketplace: str
    date: date
    qty: int
    unit_price: Decimal
    status: str
    source: Optional[str]
    external_id: Optional[str]
    allocations: List[AllocationDTO]


def _allocations(session: Session, sale_id: int) -> List[AllocationDTO]:
    rows = session.scalars(
        select(FifoAllocation)
        .where(FifoAllocation.sale_id == sale_id)
        .order_by(FifoAllocation.purchase_id)
    ).all()
    return [
        AllocationDTO(
            purchase_id=row.purchase_id,
            qty=row.qty,
            cost_per_unit=money(row.cost_per_unit),
        )
        for row in rows
    ]


def _to_dto(session: Session, row: Sale) -> SaleDTO:
    return SaleDTO(
        id=row.id,
        product_id=row.product_id,
        marketplace=row.marketplace,
        date=row.date,
        qty=row.qty,
        unit_price=money(row.unit_price),
        status=row.status,
        source=row.source,
        external_id=row.external_id,
        allocations=_allocations(session, row.id),
    )


def list_sales(
    session: Session,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    marketplace: Optional[str] = None,
    product_id: Optional[int] = None,
) -> List[SaleDTO]:
    query = select(Sale).order_by(Sale.date, Sale.id)
    if from_date is not None:
        query = query.where(Sale.date >= from_date)
    if to_date is not None:
        query = query.where(Sale.date <= to_date)
    if marketplace is not None:
        query = query.where(Sale.marketplace == marketplace)
    if product_id is not None:
        query = query.where(Sale.product_id == product_id)
    return [_to_dto(session, row) for row in session.scalars(query).all()]


def get_sale(session: Session, sale_id: int) -> SaleDTO:
    row = session.get(Sale, sale_id)
    if row is None:
        raise AppError("not_found", "Продажа не найдена", 404)
    return _to_dto(session, row)


def find_by_source_external(
    session: Session, source: str, external_id: str
) -> Optional[SaleDTO]:
    row = session.scalar(
        select(Sale).where(Sale.source == source, Sale.external_id == external_id)
    )
    return _to_dto(session, row) if row is not None else None


def create_sale(session: Session, data: SaleInput) -> SaleDTO:
    products_api.get_product(session, data.product_id)
    row = Sale(
        product_id=data.product_id,
        marketplace=data.marketplace,
        date=data.date,
        qty=data.qty,
        unit_price=money(data.unit_price),
        status=data.status,
        source=None,
        external_id=None,
        updated_at=datetime.now(timezone.utc),
    )
    session.add(row)
    session.flush()
    return _to_dto(session, row)


def upsert_imported_sale(
    session: Session,
    source: str,
    external_id: str,
    product_id: int,
    marketplace: str,
    sale_date: date,
    qty: int,
    unit_price: Decimal,
    status: str,
) -> Tuple[SaleDTO, Optional[int]]:
    products_api.get_product(session, product_id)
    row = session.scalar(
        select(Sale).where(Sale.source == source, Sale.external_id == external_id)
    )
    previous_product_id: Optional[int] = None
    now = datetime.now(timezone.utc)
    if row is None:
        row = Sale(
            product_id=product_id,
            marketplace=marketplace,
            date=sale_date,
            qty=qty,
            unit_price=money(unit_price),
            status=status,
            source=source,
            external_id=external_id,
            updated_at=now,
        )
        session.add(row)
    else:
        previous_product_id = row.product_id
        row.product_id = product_id
        row.marketplace = marketplace
        row.date = sale_date
        row.qty = qty
        row.unit_price = money(unit_price)
        row.status = status
        row.updated_at = now
    session.flush()
    return _to_dto(session, row), previous_product_id


def update_sale_status(session: Session, sale_id: int, status: str) -> SaleDTO:
    row = session.get(Sale, sale_id)
    if row is None:
        raise AppError("not_found", "Продажа не найдена", 404)
    row.status = status
    row.updated_at = datetime.now(timezone.utc)
    session.flush()
    return _to_dto(session, row)


def recalculate_product(
    session: Session, product_id: int, purchase_lots: Iterable[PurchaseLot]
) -> None:
    lots = list(purchase_lots)
    sale_rows = session.scalars(
        select(Sale).where(Sale.product_id == product_id).order_by(Sale.date, Sale.id)
    ).all()
    sale_ids = [row.id for row in sale_rows]
    if sale_ids:
        session.execute(delete(FifoAllocation).where(FifoAllocation.sale_id.in_(sale_ids)))
    try:
        result = calculate_fifo(
            lots,
            [
                SaleItem(id=row.id, date=row.date, qty=row.qty, status=row.status)
                for row in sale_rows
            ],
        )
    except InsufficientStock as exc:
        raise AppError(
            "insufficient_stock",
            str(exc),
            409,
            {
                "product_id": product_id,
                "sale_id": exc.sale_id,
                "date": exc.sale_date.isoformat(),
                "shortage": exc.shortage,
            },
        ) from exc

    for item in result.allocations:
        session.add(
            FifoAllocation(
                sale_id=item.sale_id,
                purchase_id=item.purchase_id,
                qty=item.qty,
                cost_per_unit=money(item.cost_per_unit),
            )
        )
    session.flush()
    _verify_invariants(session, product_id, lots, sale_rows)


def _verify_invariants(
    session: Session, product_id: int, lots: List[PurchaseLot], sale_rows: List[Sale]
) -> None:
    lot_qty = {lot.id: lot.qty for lot in lots}
    used = {lot_id: 0 for lot_id in lot_qty}
    for sale in sale_rows:
        allocated = sum(item.qty for item in _allocations(session, sale.id))
        expected = 0 if sale.status == "returned" else sale.qty
        if allocated != expected:
            raise RuntimeError(
                f"Нарушен FIFO-инвариант продажи {sale.id}: {allocated} != {expected}"
            )
        for item in _allocations(session, sale.id):
            used[item.purchase_id] = used.get(item.purchase_id, 0) + item.qty
            purchase = next((lot for lot in lots if lot.id == item.purchase_id), None)
            if purchase is None or purchase.date > sale.date:
                raise RuntimeError(f"Некорректная FIFO-партия продажи {sale.id}")
    for lot_id, quantity in used.items():
        if quantity > lot_qty.get(lot_id, 0):
            raise RuntimeError(f"Партия {lot_id} израсходована сверх количества")
