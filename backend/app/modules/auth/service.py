from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AUTH_SECRET, AUTH_TOKEN_MINUTES
from app.modules.auth.models import User
from app.shared.errors import AppError


_password_hasher = PasswordHasher()


@dataclass(frozen=True)
class UserDTO:
    id: int
    username: str
    role: str
    active: bool


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def _to_dto(user: User) -> UserDTO:
    return UserDTO(
        id=user.id,
        username=user.username,
        role=user.role,
        active=user.active,
    )


def authenticate(session: Session, username: str, password: str) -> Optional[UserDTO]:
    user = session.scalar(select(User).where(User.username == username))
    if user is None or not user.active:
        return None
    try:
        _password_hasher.verify(user.password_hash, password)
    except (VerifyMismatchError, VerificationError):
        return None
    return _to_dto(user)


def create_token(user: UserDTO) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=AUTH_TOKEN_MINUTES),
    }
    return jwt.encode(payload, AUTH_SECRET, algorithm="HS256")


def get_current_user(session: Session, token: str) -> UserDTO:
    try:
        payload = jwt.decode(token, AUTH_SECRET, algorithms=["HS256"])
        user_id = int(payload["sub"])
    except Exception as exc:
        raise AppError("unauthorized", "Требуется вход", 401) from exc
    user = session.get(User, user_id)
    if user is None or not user.active:
        raise AppError("unauthorized", "Требуется вход", 401)
    return _to_dto(user)


def create_user_if_missing(
    session: Session, username: str, password: str, role: str
) -> UserDTO:
    user = session.scalar(select(User).where(User.username == username))
    if user is not None:
        return _to_dto(user)
    user = User(
        username=username,
        password_hash=hash_password(password),
        role=role,
        active=True,
    )
    session.add(user)
    session.flush()
    return _to_dto(user)
