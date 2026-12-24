from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, Iterable, List

from app.shared.errors import InsufficientStock
from app.shared.money import money


ACTIVE_STATUSES = {"sold_final", "sold_returnable"}
VALID_STATUSES = ACTIVE_STATUSES | {"returned"}


@dataclass(frozen=True)
class PurchaseLot:
    id: int
    date: date
    qty: int
    unit_price: Decimal


@dataclass(frozen=True)
class SaleItem:
    id: int
    date: date
    qty: int
    status: str


@dataclass(frozen=True)
class Allocation:
    sale_id: int
    purchase_id: int
    qty: int
    cost_per_unit: Decimal


@dataclass
class FifoResult:
    allocations: List[Allocation] = field(default_factory=list)
    remaining: Dict[int, int] = field(default_factory=dict)


def calculate_fifo(
    purchases: Iterable[PurchaseLot], sales: Iterable[SaleItem]
) -> FifoResult:
    lots = sorted(list(purchases), key=lambda item: (item.date, item.id))
    ordered_sales = sorted(list(sales), key=lambda item: (item.date, item.id))

    remaining = {lot.id: lot.qty for lot in lots}
    allocations: List[Allocation] = []
    lot_index = 0

    for sale in ordered_sales:
        if sale.status == "returned":
            continue
        if sale.status not in VALID_STATUSES:
            raise ValueError(f"Неизвестный статус продажи: {sale.status}")

        while lot_index < len(lots) and lots[lot_index].date <= sale.date:
            lot_index += 1

        need = sale.qty
        for lot in lots[:lot_index]:
            if need == 0:
                break
            available = remaining[lot.id]
            if available <= 0:
                continue
            take = min(available, need)
            remaining[lot.id] -= take
            need -= take
            allocations.append(
                Allocation(
                    sale_id=sale.id,
                    purchase_id=lot.id,
                    qty=take,
                    cost_per_unit=money(lot.unit_price),
                )
            )

        if need:
            raise InsufficientStock(sale.id, sale.date, need)

    return FifoResult(allocations=allocations, remaining=remaining)
