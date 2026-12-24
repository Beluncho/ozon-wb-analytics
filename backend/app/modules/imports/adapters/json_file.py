import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional

from app.modules.imports.adapters.base import (
    MarketplaceExpenseDTO,
    MarketplaceSaleDTO,
)


class JsonFileSource:
    def __init__(self, source: str, path: Path) -> None:
        self.source = source
        self.path = path

    def _load(self) -> dict:
        with self.path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("source") != self.source:
            raise ValueError(f"Источник в файле не совпадает с {self.source}")
        return payload

    def fetch_sales(self, since: Optional[datetime] = None) -> List[MarketplaceSaleDTO]:
        payload = self._load()
        return [
            MarketplaceSaleDTO(
                external_id=str(item["external_id"]),
                external_sku=str(item["external_sku"]),
                date=date.fromisoformat(str(item["date"])),
                qty=int(item["qty"]),
                unit_price=Decimal(str(item["unit_price"])),
                status=str(item.get("status", "sold_final")),
                marketplace=str(item.get("marketplace", self.source)),
                raw_payload=item,
            )
            for item in payload.get("sales", [])
        ]

    def fetch_expenses(
        self, since: Optional[datetime] = None
    ) -> List[MarketplaceExpenseDTO]:
        payload = self._load()
        return [
            MarketplaceExpenseDTO(
                external_sale_id=str(item["external_sale_id"]),
                commission=Decimal(str(item.get("commission", "0"))),
                logistics=Decimal(str(item.get("logistics", "0"))),
                advertising=Decimal(str(item.get("advertising", "0"))),
                raw_payload=item,
            )
            for item in payload.get("expenses", [])
        ]
