from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.engines.recommendation import (
    RecommendationRequest,
    RecommendationResponse,
    recommend_equipment,
)
from app.schemas.common import ApiResponse, ResponseMeta

router = APIRouter(prefix="/recommend", tags=["Recommendations"])


@router.post(
    "",
    response_model=ApiResponse[RecommendationResponse],
    summary="10-step explainable agricultural equipment recommendation",
)
# Run the 10-step explainable equipment recommendation pipeline and return results.
def get_recommendations(
    payload: RecommendationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ApiResponse[RecommendationResponse]:
    result = recommend_equipment(db=db, req=payload)
    return ApiResponse(
        success=True,
        data=result,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
