from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies.auth import require_roles
from app.modules.imports import public_api as imports_api
from app.shared.schemas import ImportInput


router = APIRouter(tags=["imports"])
operator_roles = require_roles("operator", "admin")


@router.post("/import")
def import_data(
    payload: Optional[ImportInput] = None,
    session: Session = Depends(get_session),
    user=Depends(operator_roles),
):
    source = payload.source if payload is not None else "all"
    return {"runs": imports_api.run_import(session, source)}


@router.get("/sync/status")
def sync_status(
    session: Session = Depends(get_session),
    user=Depends(operator_roles),
):
    return imports_api.get_sync_status(session)


@router.get("/sync/logs")
def sync_logs(
    limit: int = Query(50, ge=1, le=500),
    session: Session = Depends(get_session),
    user=Depends(require_roles("admin")),
):
    return imports_api.get_sync_logs(session, limit)


@router.get("/data-quality")
def data_quality(
    session: Session = Depends(get_session),
    user=Depends(require_roles("admin")),
):
    return imports_api.get_data_quality(session)
