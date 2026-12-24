from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies.auth import authenticated
from app.modules.products import public_api as products_api


router = APIRouter(prefix="/products", tags=["products"])


def _product(product) -> dict:
    return {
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
    }


@router.get("")
def products(session: Session = Depends(get_session), user=Depends(authenticated)):
    return [_product(item) for item in products_api.list_products(session)]
