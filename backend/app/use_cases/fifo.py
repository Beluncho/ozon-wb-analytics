from sqlalchemy.orm import Session

from app.modules.products import public_api as products_api
from app.modules.purchases import public_api as purchases_api
from app.modules.sales import public_api as sales_api


def recalculate_product(session: Session, product_id: int) -> None:
    products_api.get_product(session, product_id)
    lots = purchases_api.list_fifo_lots(session, product_id)
    sales_api.recalculate_product(session, product_id, lots)
