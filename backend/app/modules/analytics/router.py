from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies.auth import authenticated
from app.dependencies.period import period_query
from app.modules.analytics import public_api as analytics_api


router = APIRouter(tags=["analytics"])


@router.get("/summary")
def summary(
    period=Depends(period_query),
    session: Session = Depends(get_session),
    user=Depends(authenticated),
):
    return analytics_api.get_summary(session, period[0], period[1])


@router.get("/products/{product_id}/details")
def product_details(
    product_id: int,
    period=Depends(period_query),
    session: Session = Depends(get_session),
    user=Depends(authenticated),
):
    return analytics_api.get_product_details(session, product_id, period[0], period[1])
