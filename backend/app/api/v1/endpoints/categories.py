from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.dependencies.db import get_db
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", summary="List active equipment categories with published counts")
# Return all active equipment categories with published equipment counts.
def list_categories(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.get_categories(db)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
