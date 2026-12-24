from typing import Callable

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.db import get_session
from app.modules.auth import public_api as auth_api
from app.modules.auth.public_api import UserDTO
from app.shared.errors import AppError


def current_user(
    request: Request, session: Session = Depends(get_session)
) -> UserDTO:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise AppError("unauthorized", "Требуется вход", 401)
    token = header[7:].strip()
    if not token:
        raise AppError("unauthorized", "Требуется вход", 401)
    return auth_api.get_current_user(session, token)


def require_roles(*roles: str) -> Callable:
    def dependency(user: UserDTO = Depends(current_user)) -> UserDTO:
        if user.role not in roles:
            raise AppError("forbidden", "Недостаточно прав", 403)
        return user

    return dependency


def authenticated(user: UserDTO = Depends(current_user)) -> UserDTO:
    return user
