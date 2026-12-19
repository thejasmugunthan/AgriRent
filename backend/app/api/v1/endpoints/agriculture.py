from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/agriculture", tags=["Agriculture"])


@router.get("/crops", summary="List active agricultural crops")
# Return active agricultural crops with optional crop type filtering.
def list_crops(
    request: Request,
    cropType: str | None = Query(default=None, max_length=40),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.list_crops(db, crop_type=cropType)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get(
    "/crops/{crop_id}/operations",
    summary="List ordered field operations and mapped equipment categories for a crop",
)
# Return ordered field operations and equipment categories for a crop.
def get_crop_operations(
    crop_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.get_crop_operations(db, crop_id)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
