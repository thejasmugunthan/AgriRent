from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.auth import User
from app.schemas.users import AddressCreateRequest, AddressUpdateRequest, UserProfileUpdateRequest
from app.services.auth_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])
locations_router = APIRouter(prefix="/locations", tags=["Locations"])


@router.get("/me", summary="Get authenticated user profile")
# Return the authenticated user's full profile.
def get_my_profile(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    data = UserService.get_profile(current_user)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.patch("/me", summary="Update authenticated user profile")
# Update the authenticated user's name or phone number with optional RowVersion check.
def update_my_profile(
    payload: UserProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = UserService.update_profile(db, current_user, payload, request=request)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/me/addresses", summary="List active addresses for the authenticated user")
# Return all active addresses belonging to the current user.
def list_my_addresses(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = UserService.list_addresses(db, current_user.user_id)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post(
    "/me/addresses",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new address for the authenticated user",
)
# Create a new address record for the authenticated user.
def create_my_address(
    payload: AddressCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = UserService.create_address(db, current_user, payload, request=request)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.patch("/me/addresses/{address_id}", summary="Update an existing user address")
# Update an existing address owned by the authenticated user.
def update_my_address(
    address_id: int,
    payload: AddressUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = UserService.update_address(db, current_user, address_id, payload, request=request)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.delete("/me/addresses/{address_id}", summary="Deactivate an existing user address")
# Soft-delete an address owned by the authenticated user.
def delete_my_address(
    address_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    UserService.delete_address(db, current_user, address_id, request=request)
    return {
        "success": True,
        "data": {"deleted": True, "addressId": address_id},
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@locations_router.get("/states", summary="List active states and union territories")
# List all active Indian states and union territories.
def list_states(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = UserService.list_states(db)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@locations_router.get("/districts", summary="List active districts optionally filtered by stateId")
# List active districts, optionally filtered by stateId.
def list_districts(
    request: Request,
    stateId: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = UserService.list_districts(db, state_id=stateId)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
