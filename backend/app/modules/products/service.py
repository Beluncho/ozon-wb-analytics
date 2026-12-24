from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.products.models import MarketplaceListing, Product
from app.shared.errors import AppError


@dataclass(frozen=True)
class ListingDTO:
    id: int
    marketplace: str
    external_sku: str
    external_product_id: Optional[str]


@dataclass(frozen=True)
class ProductDTO:
    id: int
    sku: str
    name: str
    listings: List[ListingDTO]


def _to_dto(session: Session, product: Product) -> ProductDTO:
    listings = session.scalars(
        select(MarketplaceListing)
        .where(MarketplaceListing.product_id == product.id)
        .order_by(MarketplaceListing.marketplace, MarketplaceListing.external_sku)
    ).all()
    return ProductDTO(
        id=product.id,
        sku=product.sku,
        name=product.name,
        listings=[
            ListingDTO(
                id=item.id,
                marketplace=item.marketplace,
                external_sku=item.external_sku,
                external_product_id=item.external_product_id,
            )
            for item in listings
        ],
    )


def list_products(session: Session) -> List[ProductDTO]:
    products = session.scalars(select(Product).order_by(Product.id)).all()
    return [_to_dto(session, product) for product in products]


def get_product(session: Session, product_id: int) -> ProductDTO:
    product = session.get(Product, product_id)
    if product is None:
        raise AppError("not_found", "Товар не найден", 404)
    return _to_dto(session, product)


def find_by_marketplace_sku(
    session: Session, marketplace: str, external_sku: str
) -> Optional[ProductDTO]:
    listing = session.scalar(
        select(MarketplaceListing).where(
            MarketplaceListing.marketplace == marketplace,
            MarketplaceListing.external_sku == external_sku,
        )
    )
    if listing is None:
        return None
    return _to_dto(session, session.get(Product, listing.product_id))


def create_product(session: Session, sku: str, name: str) -> ProductDTO:
    product = Product(sku=sku, name=name)
    session.add(product)
    session.flush()
    return _to_dto(session, product)


def create_listing(
    session: Session,
    product_id: int,
    marketplace: str,
    external_sku: str,
    external_product_id: Optional[str] = None,
) -> ListingDTO:
    get_product(session, product_id)
    listing = MarketplaceListing(
        product_id=product_id,
        marketplace=marketplace,
        external_sku=external_sku,
        external_product_id=external_product_id,
    )
    session.add(listing)
    session.flush()
    return ListingDTO(
        id=listing.id,
        marketplace=listing.marketplace,
        external_sku=listing.external_sku,
        external_product_id=listing.external_product_id,
    )
