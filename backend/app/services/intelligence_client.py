from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.engines.agri_context import get_regional_agri_context
from app.engines.nl_parser import (
    SearchParseRequest,
    SearchParseResponse,
    parse_natural_language_query,
    summarize_applied_filters,
)
from app.engines.pricing import (
    BookingChargeInput,
    PricingEstimateRequest as EnginePricingEstimateRequest,
    estimate_equipment_pricing,
)
from app.engines.recommendation import (
    RecommendationRequest,
    recommend_equipment,
)
from app.schemas.intelligence import IntelligenceQueryRequest
from app.schemas.marketplace import PricingEstimateRequest


class IntelligenceClient:
    """In-process intelligence facade invoking deterministic engines directly over SQLAlchemy."""

    @staticmethod
    def _build_recommendation_request(
        payload: IntelligenceQueryRequest | RecommendationRequest | dict[str, Any],
    ) -> RecommendationRequest:
        if isinstance(payload, RecommendationRequest):
            return payload

        if isinstance(payload, IntelligenceQueryRequest):
            parsed = parse_natural_language_query(payload.query)
            budget = (
                Decimal(str(payload.budget_per_day))
                if payload.budget_per_day is not None
                else parsed.max_price_per_day
            )
            return RecommendationRequest(
                crop=payload.crop or parsed.crop,
                operation_keyword=parsed.operation_keyword,
                category_slug=parsed.category_slug,
                location=payload.location or parsed.location,
                state_code=parsed.state_code,
                postal_code=parsed.postal_code,
                rental_days=payload.rental_days or parsed.rental_days,
                max_price_per_day=budget,
            )

        # Dict payload: validate directly against RecommendationRequest if it has structured fields,
        # otherwise fall back to parsing a natural-language "query" key if supplied.
        data = dict(payload)
        if "query" in data and not any(
            k in data for k in ("operationKeyword", "operation_keyword", "categorySlug", "category_slug")
        ):
            query_text = str(data.pop("query"))
            parsed = parse_natural_language_query(query_text)
            raw_budget = data.get("max_price_per_day") or data.get("maxPricePerDay") or data.get("budget_per_day") or data.get("budgetPerDay")
            budget = Decimal(str(raw_budget)) if raw_budget is not None else parsed.max_price_per_day
            return RecommendationRequest(
                crop=data.get("crop") or parsed.crop,
                operation_keyword=parsed.operation_keyword,
                category_slug=parsed.category_slug,
                location=data.get("location") or parsed.location,
                state_code=data.get("state_code") or data.get("stateCode") or parsed.state_code,
                district=data.get("district"),
                postal_code=data.get("postal_code") or data.get("postalCode") or parsed.postal_code,
                latitude=data.get("latitude"),
                longitude=data.get("longitude"),
                start_at=data.get("start_at") or data.get("startAt"),
                end_at=data.get("end_at") or data.get("endAt"),
                rental_days=data.get("rental_days") or data.get("rentalDays") or parsed.rental_days,
                max_price_per_day=budget,
                include_unavailable_alternatives=data.get(
                    "include_unavailable_alternatives",
                    data.get("includeUnavailableAlternatives", True),
                ),
                allow_out_of_state=data.get(
                    "allow_out_of_state",
                    data.get("allowOutOfState", False),
                ),
                limit=data.get("limit", 20),
            )
        return RecommendationRequest.model_validate(data)

    @classmethod
    def parse_search(
        cls,
        payload: SearchParseRequest | str,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Parse a natural-language query into structured filters in-process."""
        _ = request_id
        raw_query = payload.query if isinstance(payload, SearchParseRequest) else str(payload)
        filters = parse_natural_language_query(raw_query)
        response = SearchParseResponse(
            raw_query=raw_query,
            filters=filters,
            applied_filters=summarize_applied_filters(filters),
        )
        return response.model_dump(mode="json", by_alias=True)

    @classmethod
    async def search(
        cls,
        payload: IntelligenceQueryRequest | BaseModel | dict[str, Any],
        db: Session | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Parse a natural-language query and run the 10-step recommendation pipeline in-process."""
        _ = request_id
        if db is None:
            raise ValueError("A SQLAlchemy Session is required for in-process intelligence search.")

        if isinstance(payload, BaseModel):
            raw_data = payload.model_dump(by_alias=False)
        else:
            raw_data = dict(payload)

        raw_query = str(raw_data["query"])
        filters = parse_natural_language_query(raw_query)
        applied = summarize_applied_filters(filters)

        raw_budget = (
            raw_data.get("budget_per_day")
            if raw_data.get("budget_per_day") is not None
            else raw_data.get("max_price_per_day")
        )
        max_price = Decimal(str(raw_budget)) if raw_budget is not None else filters.max_price_per_day

        start_at: datetime | None = raw_data.get("start_at")
        end_at: datetime | None = raw_data.get("end_at")

        rec_req = RecommendationRequest(
            crop=raw_data.get("crop") or filters.crop,
            operation_keyword=filters.operation_keyword,
            category_slug=filters.category_slug,
            location=raw_data.get("location") or filters.location,
            state_code=filters.state_code,
            postal_code=filters.postal_code,
            latitude=raw_data.get("latitude"),
            longitude=raw_data.get("longitude"),
            start_at=start_at,
            end_at=end_at,
            rental_days=raw_data.get("rental_days") or filters.rental_days,
            max_price_per_day=max_price,
            include_unavailable_alternatives=raw_data.get("include_unavailable_alternatives", True),
            allow_out_of_state=raw_data.get("allow_out_of_state", False),
            limit=raw_data.get("limit", 20),
        )
        rec_result = recommend_equipment(db=db, req=rec_req)

        return {
            "rawQuery": raw_query,
            "parsedFilters": filters.model_dump(mode="json", by_alias=True),
            "appliedFilters": applied,
            "cropResolved": rec_result.crop_resolved,
            "operationsMatched": rec_result.operations_matched,
            "recommendedCategories": [
                item.model_dump(mode="json", by_alias=True)
                for item in rec_result.recommended_categories
            ],
            "recommendations": [
                item.model_dump(mode="json", by_alias=True)
                for item in rec_result.recommendations
            ],
            "unavailableAlternatives": [
                item.model_dump(mode="json", by_alias=True)
                for item in rec_result.unavailable_alternatives
            ],
            "totalCandidatesEvaluated": rec_result.total_candidates_evaluated,
            "limitations": rec_result.limitations,
            "pipelineStepsExecuted": rec_result.pipeline_steps_executed,
        }

    @classmethod
    async def recommend(
        cls,
        payload: IntelligenceQueryRequest | RecommendationRequest | dict[str, Any],
        db: Session | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Run the 10-step explainable equipment recommendation pipeline in-process."""
        _ = request_id
        if db is None:
            raise ValueError("A SQLAlchemy Session is required for in-process recommendations.")

        rec_req = cls._build_recommendation_request(payload)
        result = recommend_equipment(db=db, req=rec_req)
        return result.model_dump(mode="json", by_alias=True)

    @classmethod
    async def pricing_estimate(
        cls,
        payload: PricingEstimateRequest | EnginePricingEstimateRequest | dict[str, Any],
        db: Session | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Compute deterministic rental pricing estimates in-process."""
        _ = request_id
        if isinstance(payload, EnginePricingEstimateRequest):
            engine_req = payload
        elif isinstance(payload, PricingEstimateRequest):
            charges = [
                BookingChargeInput(
                    charge_type=c.charge_type,
                    description=c.description,
                    amount=c.amount,
                )
                for c in payload.booking_charges
            ]
            engine_req = EnginePricingEstimateRequest(
                equipment_id=payload.equipment_id,
                rental_price_per_day=payload.rental_price_per_day,
                security_deposit=payload.security_deposit,
                rental_days=payload.rental_days,
                start_at=payload.start_at,
                end_at=payload.end_at,
                booking_charges=charges,
                include_tax=payload.include_tax,
            )
        else:
            engine_req = EnginePricingEstimateRequest.model_validate(payload)

        breakdown = estimate_equipment_pricing(db=db, req=engine_req)
        return breakdown.model_dump(mode="json", by_alias=True)

    @classmethod
    async def agriculture_context(
        cls,
        db: Session | None = None,
        *,
        state_code: str = "KA",
        district: str | None = None,
        crop: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Return regional agricultural mechanization context in-process."""
        _ = request_id
        context = get_regional_agri_context(
            db=db,
            state_code=state_code,
            district=district,
            crop=crop,
        )
        return context.model_dump(mode="json", by_alias=True)
