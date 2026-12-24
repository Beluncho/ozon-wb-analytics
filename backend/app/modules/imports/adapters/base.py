from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Protocol


@dataclass(frozen=True)
class MarketplaceSaleDTO:
    external_id: str
    external_sku: str
    date: date
    qty: int
    unit_price: Decimal
    status: str
    marketplace: str
    raw_payload: Dict[str, Any]


@dataclass(frozen=True)
class MarketplaceExpenseDTO:
    external_sale_id: str
    commission: Decimal
    logistics: Decimal
    advertising: Decimal
    raw_payload: Dict[str, Any]


class MarketplaceSource(Protocol):
    source: str

    def fetch_sales(self, since: Optional[datetime]) -> List[MarketplaceSaleDTO]:
        ...

    def fetch_expenses(self, since: Optional[datetime]) -> List[MarketplaceExpenseDTO]:
        ...
