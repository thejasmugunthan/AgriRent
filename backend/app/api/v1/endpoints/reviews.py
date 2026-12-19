from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.auth import User
from app.schemas.marketplace import ReviewCreateRequest
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.get("/featured", summary="List featured visible equipment reviews")
# List featured visible reviews for the public marketplace.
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


@router.post("", status_code=status.HTTP_201_CREATED, summary="Submit a verified equipment review")
# Create a verified review for a completed booking without duplicates.
def create_review(
    payload: ReviewCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.create_review(db, current_user.user_id, payload)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
