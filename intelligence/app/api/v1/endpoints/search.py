from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.engines.nl_parser import (
    ParsedSearchFilters,
    SearchParseRequest,
    SearchParseResponse,
    parse_natural_language_query,
    summarize_applied_filters,
)
from app.engines.recommendation import (
    RecommendationRequest,
    RecommendedCategoryItem,
    RecommendedEquipmentItem,
    recommend_equipment,
)
from app.schemas.common import ApiResponse, CamelModel, ResponseMeta, StrictCamelModel

router = APIRouter(prefix="/search", tags=["Natural Language Search"])


class NaturalLanguageSearchRequest(StrictCamelModel):
    query: str = Field(..., min_length=2, max_length=500)
    start_at: datetime | None = None
    end_at: datetime | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    include_unavailable_alternatives: bool = True
    allow_out_of_state: bool = False
    limit: int = Field(default=20, ge=1, le=50)


class NaturalLanguageSearchResponse(CamelModel):
    raw_query: str
    parsed_filters: ParsedSearchFilters
    applied_filters: list[str]
    crop_resolved: str | None = None
    operations_matched: list[str] = Field(default_factory=list)
    recommended_categories: list[RecommendedCategoryItem] = Field(default_factory=list)
    recommendations: list[RecommendedEquipmentItem] = Field(default_factory=list)
    unavailable_alternatives: list[RecommendedEquipmentItem] = Field(default_factory=list)
    total_candidates_evaluated: int = 0
    limitations: list[str] = Field(default_factory=list)
    pipeline_steps_executed: list[str] = Field(default_factory=list)


@router.post(
    "/parse",
    response_model=ApiResponse[SearchParseResponse],
    summary="Parse natural language query into validated ParsedSearchFilters",
)
# Parse a natural language query string into structured search filters.
def parse_search_query(
    payload: SearchParseRequest,
    request: Request,
) -> ApiResponse[SearchParseResponse]:
    filters = parse_natural_language_query(payload.query)
    return ApiResponse(
        success=True,
        data=SearchParseResponse(
            raw_query=payload.query,
            filters=filters,
            applied_filters=summarize_applied_filters(filters),
        ),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post(
    "",
    response_model=ApiResponse[NaturalLanguageSearchResponse],
    summary="Parse natural language query and execute parameterized equipment search",
)
# Parse a natural language query and execute parameterized equipment recommendations.
def execute_natural_language_search(
    payload: NaturalLanguageSearchRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ApiResponse[NaturalLanguageSearchResponse]:
    filters = parse_natural_language_query(payload.query)
    applied = summarize_applied_filters(filters)

    rec_req = RecommendationRequest(
        crop=filters.crop,
        operation_keyword=filters.operation_keyword,
        category_slug=filters.category_slug,
        location=filters.location,
        state_code=filters.state_code,
        postal_code=filters.postal_code,
        latitude=payload.latitude,
        longitude=payload.longitude,
        start_at=payload.start_at,
        end_at=payload.end_at,
        rental_days=filters.rental_days,
        max_price_per_day=filters.max_price_per_day,
        include_unavailable_alternatives=payload.include_unavailable_alternatives,
        allow_out_of_state=payload.allow_out_of_state,
        limit=payload.limit,
    )
    rec_result = recommend_equipment(db=db, req=rec_req)

    return ApiResponse(
        success=True,
        data=NaturalLanguageSearchResponse(
            raw_query=payload.query,
            parsed_filters=filters,
            applied_filters=applied,
            crop_resolved=rec_result.crop_resolved,
            operations_matched=rec_result.operations_matched,
            recommended_categories=rec_result.recommended_categories,
            recommendations=rec_result.recommendations,
            unavailable_alternatives=rec_result.unavailable_alternatives,
            total_candidates_evaluated=rec_result.total_candidates_evaluated,
            limitations=rec_result.limitations,
            pipeline_steps_executed=rec_result.pipeline_steps_executed,
        ),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
