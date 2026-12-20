from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.auth import User
from app.schemas.auth import LoginRequest, RefreshTokenRequest, RegisterRequest
from app.services.auth_service import REFRESH_COOKIE_NAME, AuthService, build_auth_user_dto

router = APIRouter(prefix="/auth", tags=["Auth"])


# Set the httpOnly refresh token cookie on the outgoing HTTP response.
def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    is_deployed = settings.ENVIRONMENT in ("production", "staging")
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=is_deployed,
        samesite="none" if is_deployed else "lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


# Clear the httpOnly refresh token cookie on the outgoing HTTP response.
def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    is_deployed = settings.ENVIRONMENT in ("production", "staging")
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=is_deployed,
        samesite="none" if is_deployed else "lax",
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Register a Farmer or EquipmentOwner account",
)
# Register a new user account and set an httpOnly refresh cookie.
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    token_data, raw_refresh_token = AuthService.register(db, payload, request=request)
    _set_refresh_cookie(response, raw_refresh_token)
    return {
        "success": True,
        "data": token_data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/login", summary="Authenticate with email and password")
# Authenticate a user, enforce lockout rules, and issue access and refresh tokens.
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    token_data, raw_refresh_token = AuthService.login(db, payload, request=request)
    _set_refresh_cookie(response, raw_refresh_token)
    return {
        "success": True,
        "data": token_data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/refresh", summary="Rotate refresh token and issue a new access token")
# Rotate the refresh token from cookie or body fallback and return a fresh access token.
def refresh_token(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_token = request.cookies.get(REFRESH_COOKIE_NAME) or (
        payload.refreshToken if payload else None
    )
    token_data, new_refresh_token = AuthService.refresh(db, raw_token, request=request)
    _set_refresh_cookie(response, new_refresh_token)
    return {
        "success": True,
        "data": token_data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/logout", summary="Revoke refresh token and clear session cookie")
# Revoke the current refresh token if present and clear the refresh cookie.
def logout(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_token = request.cookies.get(REFRESH_COOKIE_NAME) or (
        payload.refreshToken if payload else None
    )
    AuthService.logout(db, raw_token, request=request)
    _clear_refresh_cookie(response)
    return {
        "success": True,
        "data": {"loggedOut": True},
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/me", summary="Get the currently authenticated user")
# Return the authenticated user's core identity DTO.
def get_me(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    user_dto = build_auth_user_dto(current_user)
    return {
        "success": True,
        "data": user_dto.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
