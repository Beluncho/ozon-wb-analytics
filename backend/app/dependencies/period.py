from datetime import date
from typing import Tuple

from fastapi import Query

from app.shared.errors import AppError


def month_bounds(today: date = None) -> Tuple[date, date]:
    current = today or date.today()
    start = current.replace(day=1)
    if current.month == 12:
        next_month = date(current.year + 1, 1, 1)
    else:
        next_month = date(current.year, current.month + 1, 1)
    from datetime import timedelta

    return start, next_month - timedelta(days=1)


def period_query(
    from_date: date = Query(None, alias="from"),
    to_date: date = Query(None, alias="to"),
) -> Tuple[date, date]:
    default_from, default_to = month_bounds()
    start = from_date or default_from
    end = to_date or default_to
    if end < start:
        raise AppError(
            "validation_error",
            "Дата окончания не может быть раньше даты начала",
            422,
        )
    return start, end
