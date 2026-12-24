from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies.auth import require_roles
from app.dependencies.period import period_query
from app.modules.products import public_api as products_api
from app.modules.purchases import public_api as purchases_api
from app.shared.money import money_str
from app.shared.schemas import PurchaseInput
from app.use_cases.operations import add_purchase


router = APIRouter(prefix="/purchases", tags=["purchases"])


def _purchase(item, product_name: str) -> dict:
    return {
        "id": item.id,
        "product_id": item.product_id,
        "product_name": product_name,
        "date": item.date.isoformat(),
        "qty": item.qty,
        "unit_price": money_str(item.unit_price),
        "total": money_str(item.qty * item.unit_price),
    }


@router.get("")
def purchases(
    period=Depends(period_query),
    session: Session = Depends(get_session),
    user=Depends(require_roles("operator", "admin")),
):
    products = {item.id: item.name for item in products_api.list_products(session)}
    return [
        _purchase(item, products.get(item.product_id, ""))
        for item in purchases_api.list_purchases(session, period[0], period[1])
    ]


@router.post("")
def create_purchase_route(
    payload: PurchaseInput,
    session: Session = Depends(get_session),
    user=Depends(require_roles("operator", "admin")),
):
    result = add_purchase(session, payload)
    product = products_api.get_product(session, result.product_id)
    return _purchase(result, product.name)
