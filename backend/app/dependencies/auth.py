from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.dependencies.db import get_db
from app.models.auth import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

_ROLE_KEY_ALIASES: dict[str, str] = {
    "FARMER": "FARMER",
    "RENTER": "FARMER",
    "EQUIPMENTOWNER": "EQUIPMENTOWNER",
    "EQUIPMENT_OWNER": "EQUIPMENTOWNER",
    "OWNER": "EQUIPMENTOWNER",
    "ADMIN": "ADMIN",
    "SUPPORT": "SUPPORT",
}


# Normalize a role name or alias to its canonical uppercase database key.
def normalize_role_key(role: str) -> str:
    cleaned = role.strip().upper()
    return _ROLE_KEY_ALIASES.get(cleaned, cleaned)


# Return active role display names assigned to a user.
def get_user_role_names(user: User) -> list[str]:
    return [
        ur.role.role_name
        for ur in user.user_roles
        if ur.role is not None and ur.role.is_active
    ]


# Decode a bearer JWT and load the corresponding active, unlocked user.
def _load_active_user_from_token(token: str, db: Session) -> User:
    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        raise AppException(
            code="UNAUTHORIZED",
            message="Invalid or expired access token",
            status_code=401,
        ) from exc

    if payload.get("type") != "access":
        raise AppException(
            code="UNAUTHORIZED",
            message="Invalid access token type",
            status_code=401,
        )

    subject = payload.get("sub")
    try:
        user_id = int(str(subject))
    except (TypeError, ValueError) as exc:
        raise AppException(
            code="UNAUTHORIZED",
            message="Invalid token subject",
            status_code=401,
        ) from exc

    stmt = (
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .where(User.user_id == user_id)
    )
    user = db.scalars(stmt).first()
    if user is None:
        raise AppException(
            code="UNAUTHORIZED",
            message="Authenticated user was not found",
            status_code=401,
        )
    if not user.is_active:
        raise AppException(
            code="ACCOUNT_INACTIVE",
            message="User account is inactive",
            status_code=403,
        )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if user.is_locked and (user.lockout_end is None or user.lockout_end > now):
        raise AppException(
            code="ACCOUNT_LOCKED",
            message="User account is temporarily locked",
            status_code=403,
        )

    return user


# Resolve the authenticated user from a required Bearer Authorization header.
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if (
        credentials is None
        or not credentials.credentials
        or credentials.scheme.lower() != "bearer"
    ):
        raise AppException(
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided",
            status_code=401,
        )
    return _load_active_user_from_token(credentials.credentials, db)


# Resolve the authenticated user if a valid Bearer token is provided, else None.
def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if (
        credentials is None
        or not credentials.credentials
        or credentials.scheme.lower() != "bearer"
    ):
        return None
    try:
        return _load_active_user_from_token(credentials.credentials, db)
    except AppException:
        return None


# Build a dependency enforcing that the authenticated user holds an allowed role.
def require_roles(*allowed_roles: str) -> Callable[..., User]:
    normalized_allowed = {normalize_role_key(role) for role in allowed_roles if role.strip()}

    # Verify that the current user possesses at least one required role.
    def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        user_role_keys = {
            normalize_role_key(ur.role.normalized_role_name)
            for ur in current_user.user_roles
            if ur.role is not None and ur.role.is_active
        }
        if normalized_allowed and not user_role_keys.intersection(normalized_allowed):
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to perform this action",
                status_code=403,
            )
        return current_user

    return _role_guard
