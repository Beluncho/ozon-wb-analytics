from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies.auth import authenticated
from app.modules.auth import public_api as auth_api
from app.shared.errors import AppError


router = APIRouter(prefix="/auth", tags=["auth"])


class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


@router.post("/login")
def login(payload: LoginInput, session: Session = Depends(get_session)):
    user = auth_api.authenticate(session, payload.username, payload.password)
    if user is None:
        raise AppError("unauthorized", "Неверный логин или пароль", 401)
    return {
        "token": auth_api.create_token(user),
        "user": {"id": user.id, "username": user.username, "role": user.role},
    }


@router.get("/me")
def me(user=Depends(authenticated)):
    return {"id": user.id, "username": user.username, "role": user.role}
