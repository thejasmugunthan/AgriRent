from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from app.schemas.intelligence import IntelligenceQueryRequest
from app.schemas.marketplace import PricingEstimateRequest
from app.services.intelligence_client import IntelligenceClient

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


@router.post("/search", summary="Forward natural-language equipment search to intelligence service")
# Forward natural-language equipment search requests to the intelligence service.
async def intelligence_search(
    payload: IntelligenceQueryRequest,
    request: Request,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = await IntelligenceClient.search(payload, request_id=request_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }


@router.post("/recommend", summary="Forward equipment recommendation request to intelligence service")
# Forward equipment recommendation requests to the intelligence service.
async def intelligence_recommend(
    payload: IntelligenceQueryRequest,
    request: Request,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = await IntelligenceClient.recommend(payload, request_id=request_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }


@router.post("/pricing/estimate", summary="Proxy rental pricing estimate to intelligence service")
# Proxy deterministic rental pricing estimate requests to the intelligence service.
async def intelligence_pricing_estimate(
    payload: PricingEstimateRequest,
    request: Request,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    data = await IntelligenceClient.pricing_estimate(payload, request_id=request_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": request_id},
    }
