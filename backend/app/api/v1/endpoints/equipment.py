from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/equipment", tags=["Equipment"])


@router.get("", summary="Search published equipment listings")
def list_equipment(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=120),
    location: str | None = Query(default=None, max_length=120),
    startDate: str | None = Query(default=None),
    endDate: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.list_equipment(
        db,
        q=q,
        category=category,
        location=location,
        start_date=startDate,
        end_date=endDate,
        page=page,
        page_size=pageSize,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/{equipment_id}", summary="Get published equipment details by ID")
def get_equipment_detail(
    equipment_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.get_equipment_detail(db, equipment_id)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
