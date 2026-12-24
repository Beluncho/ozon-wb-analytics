from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field, field_validator


def _non_negative_decimal(value) -> Decimal:
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Некорректное денежное значение") from exc
    if number < 0:
        raise ValueError("Значение не может быть отрицательным")
    return number


class PurchaseInput(BaseModel):
    product_id: int = Field(gt=0)
    date: date
    qty: int = Field(gt=0)
    unit_price: Decimal

    @field_validator("unit_price", mode="before")
    @classmethod
    def validate_price(cls, value) -> Decimal:
        return _non_negative_decimal(value)


class SaleInput(BaseModel):
    product_id: int = Field(gt=0)
    marketplace: str
    date: date
    qty: int = Field(gt=0)
    unit_price: Decimal
    status: str = "sold_final"

    @field_validator("marketplace")
    @classmethod
    def validate_marketplace(cls, value: str) -> str:
        if value not in {"ozon", "wb"}:
            raise ValueError("Площадка должна быть ozon или wb")
        return value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in {"sold_final", "sold_returnable", "returned"}:
            raise ValueError("Недопустимый статус продажи")
        return value

    @field_validator("unit_price", mode="before")
    @classmethod
    def validate_price(cls, value) -> Decimal:
        return _non_negative_decimal(value)


class ExpenseInput(BaseModel):
    commission: Decimal = Decimal("0")
    logistics: Decimal = Decimal("0")
    advertising: Decimal = Decimal("0")

    @field_validator("commission", "logistics", "advertising", mode="before")
    @classmethod
    def validate_amount(cls, value) -> Decimal:
        return _non_negative_decimal(value)


class ImportInput(BaseModel):
    source: str = "all"

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        if value not in {"ozon", "wb", "all"}:
            raise ValueError("Источник должен быть ozon, wb или all")
        return value
