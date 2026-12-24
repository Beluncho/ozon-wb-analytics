from decimal import Decimal, ROUND_HALF_UP
from typing import Any


ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def money(value: Any) -> Decimal:
    return to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def money_str(value: Any) -> str:
    return format(money(value), ".2f")


def margin(profit: Any, revenue: Any) -> float:
    revenue_decimal = to_decimal(revenue)
    if revenue_decimal == 0:
        return 0.0
    value = to_decimal(profit) / revenue_decimal * Decimal("100")
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
