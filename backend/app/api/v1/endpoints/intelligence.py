from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.engines.nl_parser import SearchParseRequest
from app.engines.recommendation import RecommendationRequest
from app.schemas.marketplace import PricingEstimateRequest
from app.services.intelligence_client import IntelligenceClient

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


class IntelligenceSearchRequest(BaseModel):
    """Combined request schema supporting both legacy IntelligenceQueryRequest and extended NL search fields."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    query: str = Field(..., min_length=2, max_length=500)
    location: str | None = Field(default=None, max_length=120)
    crop: str | None = Field(default=None, max_length=120)
    budget_per_day: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        validation_alias=AliasChoices("budget_per_day", "budgetPerDay", "max_price_per_day", "maxPricePerDay"),
    )
    rental_days: int | None = Field(
        default=None,
        ge=1,
        le=365,
        validation_alias=AliasChoices("rental_days", "rentalDays"),
    )
    start_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("start_at", "startAt"),
    )
    end_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("end_at", "endAt"),
    )
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    include_unavailable_alternatives: bool = Field(
        default=True,
        validation_alias=AliasChoices("include_unavailable_alternatives", "includeUnavailableAlternatives"),
    )
    allow_out_of_state: bool = Field(
        default=False,
        validation_alias=AliasChoices("allow_out_of_state", "allowOutOfState"),
    )
    limit: int = Field(default=20, ge=1, le=50)

    @model_validator(mode="after")
    def _validate_pairs(self) -> IntelligenceSearchRequest:
        if (self.start_at is None) != (self.end_at is None):
            raise ValueError("Both startAt and endAt must be supplied together.")
        if self.start_at is not None and self.end_at is not None and self.end_at <= self.start_at:
            raise ValueError("endAt must be strictly after startAt.")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be supplied together.")
        return self


class IntelligenceRecommendRequest(BaseModel):
    """Combined request schema supporting both legacy IntelligenceQueryRequest and structured RecommendationRequest."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    query: str | None = Field(default=None, min_length=2, max_length=500)
    crop: str | None = Field(default=None, max_length=120)
    operation_keyword: str | None = Field(
        default=None,
        max_length=120,
        validation_alias=AliasChoices("operation_keyword", "operationKeyword"),
    )
    category_slug: str | None = Field(
        default=None,
        max_length=120,
        validation_alias=AliasChoices("category_slug", "categorySlug"),
    )
    location: str | None = Field(default=None, max_length=120)
    state_code: str | None = Field(
        default=None,
        max_length=10,
        validation_alias=AliasChoices("state_code", "stateCode"),
    )
    district: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(
        default=None,
        pattern=r"^\d{6}$",
        validation_alias=AliasChoices("postal_code", "postalCode"),
    )
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    start_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("start_at", "startAt"),
    )
    end_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("end_at", "endAt"),
    )
    rental_days: int | None = Field(
        default=None,
        ge=1,
        le=365,
        validation_alias=AliasChoices("rental_days", "rentalDays"),
    )
    max_price_per_day: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        validation_alias=AliasChoices("max_price_per_day", "maxPricePerDay", "budget_per_day", "budgetPerDay"),
    )
    include_unavailable_alternatives: bool = Field(
        default=True,
        validation_alias=AliasChoices("include_unavailable_alternatives", "includeUnavailableAlternatives"),
    )
    allow_out_of_state: bool = Field(
        default=False,
        validation_alias=AliasChoices("allow_out_of_state", "allowOutOfState"),
    )
    limit: int = Field(default=20, ge=1, le=50)

    def to_recommendation_request_or_dict(self) -> RecommendationRequest | dict[str, Any]:
        if self.query:
            return self.model_dump(by_alias=False, exclude_none=True)
        return RecommendationRequest(
            crop=self.crop,
            operation_keyword=self.operation_keyword,
            category_slug=self.category_slug,
            location=self.location,
            state_code=self.state_code,
            district=self.district,
            postal_code=self.postal_code,
            latitude=self.latitude,
            longitude=self.longitude,
            start_at=self.start_at,
            end_at=self.end_at,
            rental_days=self.rental_days,
            max_price_per_day=self.max_price_per_day,
            include_unavailable_alternatives=self.include_unavailable_alternatives,
            allow_out_of_state=self.allow_out_of_state,
            limit=self.limit,
        )


@router.post("/search/parse", summary="Parse natural-language query into structured search filters")
async def intelligence_search_parse(
    payload: SearchParseRequest,
    request: Request,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = IntelligenceClient.parse_search(payload, request_id=request_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }


@router.post("/search", summary="Execute in-process natural-language equipment search")
async def intelligence_search(
    payload: IntelligenceSearchRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = await IntelligenceClient.search(payload, db=db, request_id=request_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }


@router.post("/recommend", summary="Execute in-process 10-step equipment recommendation")
async def intelligence_recommend(
    payload: IntelligenceRecommendRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = await IntelligenceClient.recommend(
        payload.to_recommendation_request_or_dict(),
        db=db,
        request_id=request_id,
    )
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }


@router.post("/pricing/estimate", summary="Compute deterministic rental pricing estimate in-process")
async def intelligence_pricing_estimate(
    payload: PricingEstimateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = await IntelligenceClient.pricing_estimate(payload, db=db, request_id=request_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }


@router.get("/agriculture/context", summary="Get regional agricultural context for KA, TN, and KL")
async def intelligence_agriculture_context(
    request: Request,
    state_code: str | None = Query(default=None, min_length=2, max_length=10),
    stateCode: str | None = Query(default=None, min_length=2, max_length=10),
    district: str | None = Query(default=None, max_length=100),
    crop: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    resolved_state = stateCode or state_code or "KA"
    data = await IntelligenceClient.agriculture_context(
        db=db,
        state_code=resolved_state,
        district=district,
        crop=crop,
        request_id=request_id,
    )
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }
