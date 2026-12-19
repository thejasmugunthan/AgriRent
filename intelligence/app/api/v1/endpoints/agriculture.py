from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.engines.agri_context import RegionalContextResponse, get_regional_agri_context
from app.schemas.common import ApiResponse, ResponseMeta

router = APIRouter(prefix="/agriculture", tags=["Agricultural Context"])


@router.get(
    "/context",
    response_model=ApiResponse[RegionalContextResponse],
    summary="Regional agricultural context for KA, TN, and KL with uncertainty disclosures",
)
# Return regional agricultural mechanization context for a state, district, and crop.
def get_agriculture_context(
    request: Request,
    state_code: str | None = Query(default=None, min_length=2, max_length=10),
    stateCode: str | None = Query(default=None, min_length=2, max_length=10),
    district: str | None = Query(default=None, max_length=100),
    crop: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> ApiResponse[RegionalContextResponse]:
    resolved_state = stateCode or state_code or "KA"
    context = get_regional_agri_context(
        db=db,
        state_code=resolved_state,
        district=district,
        crop=crop,
    )
    return ApiResponse(
        success=True,
        data=context,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
