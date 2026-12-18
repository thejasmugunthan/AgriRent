from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.get("/featured", summary="List featured visible equipment reviews")
def list_featured_reviews(
    request: Request,
    limit: int = Query(default=6, ge=1, le=20),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.get_featured_reviews(db, limit=limit)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
