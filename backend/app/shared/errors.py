from typing import Any, Optional


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class InsufficientStock(Exception):
    def __init__(self, sale_id: int, sale_date, shortage: int) -> None:
        self.sale_id = sale_id
        self.sale_date = sale_date
        self.shortage = shortage
        super().__init__(
            f"Недостаточно остатка для продажи #{sale_id} на {sale_date}: не хватает {shortage} шт."
        )
