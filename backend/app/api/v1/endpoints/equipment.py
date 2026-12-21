from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy.orm import Session

from app.dependencies.auth import require_roles
from app.dependencies.db import get_db
from app.models.auth import User
from app.schemas.marketplace import (
    AvailabilityBlockCreateRequest,
    EquipmentCreateRequest,
    EquipmentImageCreateRequest,
    EquipmentUpdateRequest,
)
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/equipment", tags=["Equipment"])
availability_router = APIRouter(prefix="/availability", tags=["Availability"])


@router.get("", summary="Search published equipment listings")
# Search published equipment listings with optional filters and pagination.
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


@router.get("/owner/me", summary="List authenticated owner's equipment listings")
# List equipment owned by the authenticated owner across statuses with pagination.
def list_owner_equipment(
    request: Request,
    status_filter: str | None = Query(default=None, alias="status", max_length=30),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.list_owner_equipment(
        db,
        current_user.user_id,
        status=status_filter,
        page=page,
        page_size=pageSize,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/{equipment_id}/availability", summary="Get equipment slot availability for a date")
# Return hourly or daily availability slots, maintenance blocks, and anonymized conflicts.
def get_equipment_slot_availability(
    equipment_id: int,
    request: Request,
    date: str = Query(..., min_length=10, max_length=10),
    rentalType: str = Query(default="daily"),
    durationHours: int | None = Query(default=None, ge=1, le=24),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.get_equipment_slot_availability(
        db,
        equipment_id,
        target_date=date,
        rental_type=rentalType,
        duration_hours=durationHours,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/{equipment_id}", summary="Get published equipment details by ID")
# Retrieve full public details for a published equipment listing.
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


@router.post("", status_code=status.HTTP_201_CREATED, summary="Create a new equipment listing")
# Create a new equipment listing for the authenticated owner.
def create_equipment(
    payload: EquipmentCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.create_equipment(db, current_user.user_id, payload)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.patch("/{equipment_id}", summary="Update an owner's equipment listing")
# Update an existing equipment listing owned by the authenticated user.
def update_equipment(
    equipment_id: int,
    payload: EquipmentUpdateRequest,
    request: Request,
    if_match: str | None = Header(default=None, alias="If-Match"),
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.update_equipment(
        db,
        equipment_id,
        current_user.user_id,
        payload,
        if_match=if_match,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.delete("/{equipment_id}", summary="Archive an owner's equipment listing")
# Archive an equipment listing when no active bookings exist.
def delete_equipment(
    equipment_id: int,
    request: Request,
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.archive_equipment(db, equipment_id, current_user.user_id)
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post(
    "/{equipment_id}/images",
    status_code=status.HTTP_201_CREATED,
    summary="Attach an uploaded image to an equipment listing",
)
# Attach an uploaded image URL and storage key to an owner's equipment.
def attach_equipment_image(
    equipment_id: int,
    payload: EquipmentImageCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.attach_equipment_image(db, equipment_id, current_user.user_id, payload)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@availability_router.get(
    "/equipment/{equipment_id}",
    summary="Get equipment availability blocks and active booking date ranges",
)
# Return availability blocks and active booking ranges for an equipment listing.
def get_equipment_availability(
    equipment_id: int,
    request: Request,
    startDate: str | None = Query(default=None),
    endDate: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.get_equipment_availability(
        db,
        equipment_id,
        start_date=startDate,
        end_date=endDate,
    )
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@availability_router.post(
    "/equipment/{equipment_id}",
    status_code=status.HTTP_201_CREATED,
    summary="Add a maintenance or blocked date range for equipment",
)
# Add an owner availability block for an equipment listing.
def create_availability_block(
    equipment_id: int,
    payload: AvailabilityBlockCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.create_availability_block(db, equipment_id, current_user.user_id, payload)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@availability_router.delete(
    "/equipment/{equipment_id}/{block_id}",
    summary="Remove an owner availability block from equipment",
)
# Delete an owner-created availability block from an equipment listing.
def delete_availability_block(
    equipment_id: int,
    block_id: int,
    request: Request,
    current_user: User = Depends(require_roles("EquipmentOwner", "Admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MarketplaceService.delete_availability_block(
        db,
        equipment_id,
        block_id,
        current_user.user_id,
    )
    return {
        "success": True,
        "data": data,
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
