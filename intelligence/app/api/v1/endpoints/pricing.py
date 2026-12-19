from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.engines.pricing import (
    PricingBreakdown,
    PricingEstimateRequest,
    estimate_equipment_pricing,
)
from app.schemas.common import ApiResponse, ResponseMeta

router = APIRouter(prefix="/pricing", tags=["Pricing"])


@router.post(
    "/estimate",
    response_model=ApiResponse[PricingBreakdown],
    summary="Deterministic rental cost breakdown without fabricated prices",
)
# Compute a deterministic rental cost breakdown for the given pricing request.
def estimate_pricing(
    payload: PricingEstimateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ApiResponse[PricingBreakdown]:
    breakdown = estimate_equipment_pricing(db=db, req=payload)
    return ApiResponse(
        success=True,
        data=breakdown,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
