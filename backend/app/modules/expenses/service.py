from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.expenses.models import Expense
from app.modules.sales import public_api as sales_api
from app.shared.errors import AppError
from app.shared.money import money
from app.shared.schemas import ExpenseInput


@dataclass(frozen=True)
class ExpenseDTO:
    id: int
    sale_id: int
    commission: Decimal
    logistics: Decimal
    advertising: Decimal
    source: Optional[str]
    external_id: Optional[str]

    @property
    def total(self) -> Decimal:
        return money(self.commission + self.logistics + self.advertising)


def _to_dto(row: Expense) -> ExpenseDTO:
    return ExpenseDTO(
        id=row.id,
        sale_id=row.sale_id,
        commission=money(row.commission),
        logistics=money(row.logistics),
        advertising=money(row.advertising),
        source=row.source,
        external_id=row.external_id,
    )


def get_expense_for_sale(session: Session, sale_id: int) -> Optional[ExpenseDTO]:
    row = session.scalar(select(Expense).where(Expense.sale_id == sale_id))
    return _to_dto(row) if row is not None else None


def upsert_expense(
    session: Session,
    sale_id: int,
    data: ExpenseInput,
    source: Optional[str] = None,
    external_id: Optional[str] = None,
) -> ExpenseDTO:
    sales_api.get_sale(session, sale_id)
    row = session.scalar(select(Expense).where(Expense.sale_id == sale_id))
    now = datetime.now(timezone.utc)
    if row is None:
        row = Expense(
            sale_id=sale_id,
            commission=money(data.commission),
            logistics=money(data.logistics),
            advertising=money(data.advertising),
            source=source,
            external_id=external_id,
            updated_at=now,
        )
        session.add(row)
    else:
        row.commission = money(data.commission)
        row.logistics = money(data.logistics)
        row.advertising = money(data.advertising)
        if source is not None:
            row.source = source
        if external_id is not None:
            row.external_id = external_id
        row.updated_at = now
    session.flush()
    return _to_dto(row)
