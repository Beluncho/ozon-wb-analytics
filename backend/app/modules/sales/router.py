from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies.auth import require_roles
from app.dependencies.period import period_query
from app.modules.analytics import public_api as analytics_api
from app.modules.expenses import public_api as expenses_api
from app.shared.money import money_str
from app.shared.schemas import ExpenseInput, SaleInput
from app.use_cases.operations import add_sale, upsert_expense


router = APIRouter(prefix="/sales", tags=["sales"])
write_roles = require_roles("operator", "admin")


@router.get("")
def sales(
    period=Depends(period_query),
    marketplace: str = Query(None),
    session: Session = Depends(get_session),
    user=Depends(write_roles),
):
    return analytics_api.get_sales_table(
        session, period[0], period[1], marketplace
    )


@router.get("/{sale_id}")
def sale_details(
    sale_id: int,
    session: Session = Depends(get_session),
    user=Depends(write_roles),
):
    return analytics_api.get_sale_details(session, sale_id)


@router.post("")
def create_sale_route(
    payload: SaleInput,
    session: Session = Depends(get_session),
    user=Depends(write_roles),
):
    result = add_sale(session, payload)
    return analytics_api.get_sale_details(session, result.id)


@router.put("/{sale_id}/expenses")
def update_expenses(
    sale_id: int,
    payload: ExpenseInput,
    session: Session = Depends(get_session),
    user=Depends(write_roles),
):
    result = upsert_expense(session, sale_id, payload)
    return {
        "sale_id": result.sale_id,
        "commission": money_str(result.commission),
        "logistics": money_str(result.logistics),
        "advertising": money_str(result.advertising),
        "total": money_str(result.total),
    }
