from sqlalchemy.orm import Session

from app.modules.expenses import public_api as expenses_api
from app.modules.purchases import public_api as purchases_api
from app.modules.sales import public_api as sales_api
from app.shared.schemas import ExpenseInput, PurchaseInput, SaleInput
from app.use_cases.fifo import recalculate_product


def _finish(session: Session):
    session.commit()


def _rollback(session: Session) -> None:
    session.rollback()


def add_purchase(session: Session, data: PurchaseInput):
    try:
        result = purchases_api.create_purchase(session, data)
        recalculate_product(session, result.product_id)
        _finish(session)
        return result
    except Exception:
        _rollback(session)
        raise


def add_sale(session: Session, data: SaleInput):
    try:
        created = sales_api.create_sale(session, data)
        recalculate_product(session, created.product_id)
        result = sales_api.get_sale(session, created.id)
        _finish(session)
        return result
    except Exception:
        _rollback(session)
        raise


def upsert_expense(session: Session, sale_id: int, data: ExpenseInput):
    try:
        result = expenses_api.upsert_expense(session, sale_id, data)
        _finish(session)
        return result
    except Exception:
        _rollback(session)
        raise


def update_sale_status(session: Session, sale_id: int, status: str):
    try:
        sale = sales_api.get_sale(session, sale_id)
        sales_api.update_sale_status(session, sale_id, status)
        recalculate_product(session, sale.product_id)
        result = sales_api.get_sale(session, sale_id)
        _finish(session)
        return result
    except Exception:
        _rollback(session)
        raise
