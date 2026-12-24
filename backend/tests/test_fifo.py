from datetime import date
from decimal import Decimal

import pytest

from app.shared.errors import InsufficientStock
from app.shared.fifo import PurchaseLot, SaleItem, calculate_fifo
from app.shared.money import margin


def test_fifo_reference_and_same_day_order():
    purchases = [
        PurchaseLot(1, date(2026, 12, 1), 1, Decimal("800.00")),
        PurchaseLot(2, date(2026, 12, 3), 3, Decimal("1000.00")),
    ]
    sales = [
        SaleItem(10, date(2026, 12, 5), 2, "sold_final"),
        SaleItem(11, date(2026, 12, 5), 1, "sold_returnable"),
    ]
    result = calculate_fifo(purchases, sales)
    assert sum(item.qty for item in result.allocations if item.sale_id == 10) == 2
    assert sum(item.qty for item in result.allocations if item.sale_id == 11) == 1
    assert result.remaining == {1: 0, 2: 1}
    assert sum(item.qty * item.cost_per_unit for item in result.allocations) == Decimal("2800.00")


def test_returned_sale_does_not_consume_stock():
    purchases = [PurchaseLot(1, date(2026, 12, 1), 2, Decimal("100.00"))]
    sales = [SaleItem(1, date(2026, 12, 2), 2, "returned")]
    result = calculate_fifo(purchases, sales)
    assert result.allocations == []
    assert result.remaining == {1: 2}


def test_insufficient_stock_reports_later_sale():
    purchases = [PurchaseLot(1, date(2026, 12, 1), 1, Decimal("100.00"))]
    sales = [
        SaleItem(1, date(2026, 12, 2), 1, "sold_final"),
        SaleItem(2, date(2026, 12, 3), 1, "sold_final"),
    ]
    with pytest.raises(InsufficientStock) as error:
        calculate_fifo(purchases, sales)
    assert error.value.sale_id == 2
    assert error.value.shortage == 1


def test_margin_rounding_half_up_and_zero_revenue():
    assert margin(Decimal("1610.00"), Decimal("6900.00")) == 23.3
    assert margin(Decimal("2325.00"), Decimal("10000.00")) == 23.3
    assert margin(Decimal("0.00"), Decimal("0.00")) == 0.0
    assert margin(Decimal("1.00"), Decimal("1600.00")) == 0.1
