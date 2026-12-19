from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.auth import User
from app.schemas.bookings import BookingActionRequest, BookingCreateRequest
from app.services.booking_service import BookingService

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("", status_code=status.HTTP_201_CREATED, summary="Create a new equipment booking")
# Create a booking transactionally after checking availability and overlap locks.
def create_booking(
    payload: BookingCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.create_booking(db, current_user.user_id, payload)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("", summary="List bookings for the authenticated farmer or equipment owner")
# List paginated bookings scoped to the current user as farmer or owner.
def list_bookings(
    request: Request,
    scope: str = Query(default="farmer"),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.list_bookings(
        db,
        current_user.user_id,
        scope=scope,
        status=status_filter,
        page=page,
        page_size=pageSize,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/analytics/owner", summary="Get owner earnings and booking analytics")
# Return aggregated earnings, status counts, top equipment, and monthly series for owners.
def get_owner_analytics(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.get_owner_analytics(db, current_user.user_id)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/analytics/farmer", summary="Get farmer spend and booking analytics")
# Return aggregated spend, status counts, top categories, and monthly series for farmers.
def get_farmer_analytics(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.get_farmer_analytics(db, current_user.user_id)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/{booking_id}", summary="Get booking details by ID")
# Retrieve full booking details for the booking renter or equipment owner.
def get_booking_detail(
    booking_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.get_booking_detail(db, booking_id, current_user.user_id)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/{booking_id}/confirm", summary="Confirm a pending booking")
# Confirm a pending booking as the equipment owner.
def confirm_booking(
    booking_id: int,
    request: Request,
    payload: BookingActionRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.transition_booking(
        db,
        booking_id,
        current_user.user_id,
        action="confirm",
        payload=payload,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/{booking_id}/start", summary="Start a confirmed booking")
# Transition a confirmed booking to ongoing as the equipment owner.
def start_booking(
    booking_id: int,
    request: Request,
    payload: BookingActionRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.transition_booking(
        db,
        booking_id,
        current_user.user_id,
        action="start",
        payload=payload,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/{booking_id}/complete", summary="Complete an ongoing booking")
# Transition an ongoing booking to completed as the equipment owner.
def complete_booking(
    booking_id: int,
    request: Request,
    payload: BookingActionRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.transition_booking(
        db,
        booking_id,
        current_user.user_id,
        action="complete",
        payload=payload,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/{booking_id}/cancel", summary="Cancel a pending or confirmed booking")
# Cancel a pending or confirmed booking as the renter or equipment owner.
def cancel_booking(
    booking_id: int,
    request: Request,
    payload: BookingActionRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = BookingService.transition_booking(
        db,
        booking_id,
        current_user.user_id,
        action="cancel",
        payload=payload,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
