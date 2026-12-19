from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import secrets
from typing import Any
import uuid

from fastapi import Request
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import create_access_token, hash_password, verify_password
from app.dependencies.auth import get_user_role_names
from app.models.auth import RefreshToken, Role, User, UserRole
from app.models.core import Address, AuditLog, District, State
from app.schemas.auth import AuthTokenData, AuthUserDTO, LoginRequest, RegisterRequest
from app.schemas.users import (
    AddressCreateRequest,
    AddressDTO,
    AddressListData,
    AddressUpdateRequest,
    DistrictDTO,
    DistrictListData,
    StateDTO,
    StateListData,
    UserProfileDTO,
    UserProfileUpdateRequest,
)

logger = logging.getLogger("agrirent.auth")

REFRESH_COOKIE_NAME = "refresh_token"
MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


# Return the current UTC timestamp without tzinfo to match SQL Server DATETIME2.
def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Hash a raw refresh token into a 32-byte SHA-256 digest for BINARY(32) storage.
def _hash_refresh_token(raw_token: str) -> bytes:
    return hashlib.sha256(raw_token.encode("utf-8")).digest()


# Generate a cryptographically random URL-safe refresh token string.
def _generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


# Encode SQL Server RowVersion bytes as an ASCII base64 string.
def _encode_row_version(row_version: bytes) -> str:
    return base64.b64encode(row_version).decode("ascii")


# Validate an optional base64 RowVersion against the current database value.
def _verify_row_version(provided_b64: str | None, actual_bytes: bytes) -> None:
    if provided_b64 is None:
        return
    try:
        decoded = base64.b64decode(provided_b64, validate=True)
    except Exception as exc:
        raise AppException(
            code="VALIDATION_ERROR",
            message="Invalid rowVersion encoding",
            status_code=422,
        ) from exc
    if decoded != actual_bytes:
        raise AppException(
            code="CONFLICT",
            message="Record was modified by another request. Please refresh and retry.",
            status_code=409,
        )


# Extract IP address, user agent, and correlation UUID from the HTTP request.
def _extract_request_metadata(
    request: Request | None,
) -> tuple[str | None, str | None, uuid.UUID | None]:
    if request is None:
        return None, None, None
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ip_address = forwarded.split(",")[0].strip()[:45] or None
    elif request.client and request.client.host:
        ip_address = request.client.host[:45]
    else:
        ip_address = None

    raw_ua = request.headers.get("User-Agent")
    user_agent = raw_ua[:500] if raw_ua else None

    correlation_id: uuid.UUID | None = None
    raw_req_id = getattr(request.state, "request_id", None)
    if raw_req_id:
        try:
            correlation_id = uuid.UUID(str(raw_req_id))
        except ValueError:
            correlation_id = None

    return ip_address, user_agent, correlation_id


# Append an audit entry to core.AuditLogs within the active database session.
def _write_audit_log(
    db: Session,
    *,
    user_id: int | None,
    schema_name: str,
    table_name: str,
    record_id: str | int,
    action_type: str,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    request: Request | None = None,
) -> None:
    ip_address, user_agent, correlation_id = _extract_request_metadata(request)
    db.add(
        AuditLog(
            user_id=user_id,
            schema_name=schema_name,
            table_name=table_name,
            record_id=str(record_id),
            action_type=action_type,
            old_values=json.dumps(old_values) if old_values is not None else None,
            new_values=json.dumps(new_values) if new_values is not None else None,
            ip_address=ip_address,
            user_agent=user_agent,
            correlation_id=correlation_id,
        )
    )


# Convert a User ORM instance and role names into an AuthUserDTO.
def build_auth_user_dto(user: User, roles: list[str] | None = None) -> AuthUserDTO:
    resolved_roles = roles if roles is not None else get_user_role_names(user)
    return AuthUserDTO(
        userId=user.user_id,
        firstName=user.first_name,
        lastName=user.last_name,
        email=user.email,
        phoneNumber=user.phone_number,
        roles=resolved_roles,
        isEmailVerified=bool(user.is_email_verified),
    )


# Convert a User ORM instance into a full UserProfileDTO.
def build_user_profile_dto(user: User) -> UserProfileDTO:
    return UserProfileDTO(
        userId=user.user_id,
        firstName=user.first_name,
        lastName=user.last_name,
        email=user.email,
        phoneNumber=user.phone_number,
        roles=get_user_role_names(user),
        isEmailVerified=bool(user.is_email_verified),
        isActive=bool(user.is_active),
        createdAt=user.created_at.isoformat() if user.created_at else None,
        lastLoginAt=user.last_login_at.isoformat() if user.last_login_at else None,
        rowVersion=_encode_row_version(user.row_version),
    )


# Convert joined Address, District, and State ORM rows into an AddressDTO.
def build_address_dto(address: Address, district: District, state: State) -> AddressDTO:
    return AddressDTO(
        addressId=address.address_id,
        userId=address.user_id,
        addressType=address.address_type,
        addressLine1=address.address_line1,
        addressLine2=address.address_line2,
        village=address.village,
        locality=address.locality,
        districtId=district.district_id,
        districtName=district.district_name,
        stateId=state.state_id,
        stateName=state.state_name,
        postalCode=address.postal_code,
        latitude=float(address.latitude) if address.latitude is not None else None,
        longitude=float(address.longitude) if address.longitude is not None else None,
        isDefault=bool(address.is_default),
        isActive=bool(address.is_active),
        rowVersion=_encode_row_version(address.row_version),
    )


class AuthService:
    """Authentication, token rotation, lockout, and audit service."""

    @staticmethod
    # Register a new user account, assign its role, and issue access/refresh tokens.
    def register(
        db: Session,
        payload: RegisterRequest,
        *,
        request: Request | None = None,
    ) -> tuple[AuthTokenData, str]:
        email = payload.email.strip()
        normalized_email = email.upper()

        existing = db.scalars(
            select(User).where(User.normalized_email == normalized_email)
        ).first()
        if existing is not None:
            raise AppException(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email is already registered",
                status_code=409,
            )

        role = db.scalars(
            select(Role).where(
                Role.normalized_role_name == payload.role.upper(),
                Role.is_active == True,  # noqa: E712
            )
        ).first()
        if role is None:
            raise AppException(
                code="ROLE_NOT_AVAILABLE",
                message=f"Requested role '{payload.role}' is not available",
                status_code=400,
            )

        now = _utc_now_naive()
        user = User(
            first_name=payload.firstName.strip(),
            last_name=payload.lastName.strip(),
            email=email,
            normalized_email=normalized_email,
            phone_number=payload.phoneNumber,
            password_hash=hash_password(payload.password),
            is_email_verified=False,
            email_verified_at=None,
            is_active=True,
            is_locked=False,
            failed_login_attempts=0,
            lockout_end=None,
            password_changed_at=now,
            last_login_at=now,
            created_at=now,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email is already registered",
                status_code=409,
            ) from exc

        db.add(
            UserRole(
                user_id=user.user_id,
                role_id=role.role_id,
                assigned_at=now,
                assigned_by=user.user_id,
            )
        )

        settings = get_settings()
        raw_refresh_token = _generate_refresh_token()
        ip_address, user_agent, _ = _extract_request_metadata(request)
        db.add(
            RefreshToken(
                user_id=user.user_id,
                token_hash=_hash_refresh_token(raw_refresh_token),
                token_family_id=uuid.uuid4(),
                created_at=now,
                expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
                created_by_ip=ip_address,
                user_agent=user_agent,
            )
        )

        _write_audit_log(
            db,
            user_id=user.user_id,
            schema_name="auth",
            table_name="Users",
            record_id=user.user_id,
            action_type="INSERT",
            new_values={"email": email, "roles": [role.role_name]},
            request=request,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email is already registered",
                status_code=409,
            ) from exc

        roles = [role.role_name]
        access_token = create_access_token(subject=user.user_id, roles=roles)
        token_data = AuthTokenData(
            accessToken=access_token,
            user=build_auth_user_dto(user, roles=roles),
        )
        return token_data, raw_refresh_token

    @staticmethod
    # Authenticate credentials, enforce lockout policy, and rotate session tokens.
    def login(
        db: Session,
        payload: LoginRequest,
        *,
        request: Request | None = None,
    ) -> tuple[AuthTokenData, str]:
        normalized_email = payload.email.strip().upper()
        stmt = (
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .where(User.normalized_email == normalized_email)
        )
        user = db.scalars(stmt).first()
        if user is None:
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password",
                status_code=401,
            )

        if not user.is_active:
            _write_audit_log(
                db,
                user_id=user.user_id,
                schema_name="auth",
                table_name="Users",
                record_id=user.user_id,
                action_type="SECURITY",
                new_values={"event": "login_blocked_inactive"},
                request=request,
            )
            db.commit()
            raise AppException(
                code="ACCOUNT_INACTIVE",
                message="User account is inactive",
                status_code=403,
            )

        now = _utc_now_naive()
        if user.is_locked:
            if user.lockout_end is None or user.lockout_end > now:
                _write_audit_log(
                    db,
                    user_id=user.user_id,
                    schema_name="auth",
                    table_name="Users",
                    record_id=user.user_id,
                    action_type="SECURITY",
                    new_values={"event": "login_blocked_locked"},
                    request=request,
                )
                db.commit()
                raise AppException(
                    code="ACCOUNT_LOCKED",
                    message="Account is locked due to repeated failed login attempts",
                    status_code=403,
                )
            user.is_locked = False
            user.lockout_end = None
            user.failed_login_attempts = 0

        try:
            verified, updated_hash = verify_password(payload.password, user.password_hash)
        except Exception:
            logger.warning("Password verification failed for user_id=%s due to hash format", user.user_id)
            verified, updated_hash = False, None

        if not verified:
            user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
            user.updated_at = now
            if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
                user.is_locked = True
                user.lockout_end = now + timedelta(minutes=LOCKOUT_MINUTES)
                _write_audit_log(
                    db,
                    user_id=user.user_id,
                    schema_name="auth",
                    table_name="Users",
                    record_id=user.user_id,
                    action_type="SECURITY",
                    new_values={
                        "event": "account_locked",
                        "failedAttempts": user.failed_login_attempts,
                    },
                    request=request,
                )
                db.commit()
                raise AppException(
                    code="ACCOUNT_LOCKED",
                    message="Account locked for 15 minutes due to repeated failed login attempts",
                    status_code=403,
                )

            _write_audit_log(
                db,
                user_id=user.user_id,
                schema_name="auth",
                table_name="Users",
                record_id=user.user_id,
                action_type="SECURITY",
                new_values={
                    "event": "failed_login",
                    "failedAttempts": user.failed_login_attempts,
                },
                request=request,
            )
            db.commit()
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password",
                status_code=401,
            )

        if updated_hash is not None:
            user.password_hash = updated_hash
            user.password_changed_at = now

        user.failed_login_attempts = 0
        user.is_locked = False
        user.lockout_end = None
        user.last_login_at = now
        user.updated_at = now

        existing_cookie_token = request.cookies.get(REFRESH_COOKIE_NAME) if request else None
        if existing_cookie_token:
            old_row = db.scalars(
                select(RefreshToken).where(
                    RefreshToken.token_hash == _hash_refresh_token(existing_cookie_token),
                    RefreshToken.revoked_at.is_(None),
                )
            ).first()
            if old_row is not None:
                old_row.revoked_at = now
                old_row.revocation_reason = "Replaced on login"

        settings = get_settings()
        raw_refresh_token = _generate_refresh_token()
        ip_address, user_agent, _ = _extract_request_metadata(request)
        db.add(
            RefreshToken(
                user_id=user.user_id,
                token_hash=_hash_refresh_token(raw_refresh_token),
                token_family_id=uuid.uuid4(),
                created_at=now,
                expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
                created_by_ip=ip_address,
                user_agent=user_agent,
            )
        )

        _write_audit_log(
            db,
            user_id=user.user_id,
            schema_name="auth",
            table_name="Users",
            record_id=user.user_id,
            action_type="LOGIN",
            new_values={"method": "password"},
            request=request,
        )
        db.commit()

        roles = get_user_role_names(user)
        access_token = create_access_token(subject=user.user_id, roles=roles)
        token_data = AuthTokenData(
            accessToken=access_token,
            user=build_auth_user_dto(user, roles=roles),
        )
        return token_data, raw_refresh_token

    @staticmethod
    # Validate and rotate a refresh token, revoking the full token family on replay.
    def refresh(
        db: Session,
        raw_refresh_token: str | None,
        *,
        request: Request | None = None,
    ) -> tuple[AuthTokenData, str]:
        if not raw_refresh_token:
            raise AppException(
                code="INVALID_REFRESH_TOKEN",
                message="Refresh token is missing",
                status_code=401,
            )

        token_hash = _hash_refresh_token(raw_refresh_token)
        existing_token = db.scalars(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).first()
        if existing_token is None:
            raise AppException(
                code="INVALID_REFRESH_TOKEN",
                message="Invalid refresh token",
                status_code=401,
            )

        now = _utc_now_naive()
        if existing_token.revoked_at is not None:
            db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.token_family_id == existing_token.token_family_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(
                    revoked_at=now,
                    revocation_reason="Refresh token reuse detected",
                )
            )
            _write_audit_log(
                db,
                user_id=existing_token.user_id,
                schema_name="auth",
                table_name="RefreshTokens",
                record_id=existing_token.refresh_token_id,
                action_type="SECURITY",
                new_values={
                    "event": "refresh_token_replay_detected",
                    "tokenFamilyId": str(existing_token.token_family_id),
                },
                request=request,
            )
            db.commit()
            raise AppException(
                code="REFRESH_TOKEN_REUSED",
                message="Refresh token reuse detected; session family revoked",
                status_code=401,
            )

        if existing_token.expires_at <= now:
            existing_token.revoked_at = now
            existing_token.revocation_reason = "Expired"
            db.commit()
            raise AppException(
                code="REFRESH_TOKEN_EXPIRED",
                message="Refresh token has expired",
                status_code=401,
            )

        user = db.scalars(
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .where(User.user_id == existing_token.user_id)
        ).first()
        if user is None:
            raise AppException(
                code="INVALID_REFRESH_TOKEN",
                message="User associated with refresh token no longer exists",
                status_code=401,
            )
        if not user.is_active:
            raise AppException(
                code="ACCOUNT_INACTIVE",
                message="User account is inactive",
                status_code=403,
            )
        if user.is_locked and (user.lockout_end is None or user.lockout_end > now):
            raise AppException(
                code="ACCOUNT_LOCKED",
                message="User account is temporarily locked",
                status_code=403,
            )

        settings = get_settings()
        new_raw_token = _generate_refresh_token()
        ip_address, user_agent, _ = _extract_request_metadata(request)
        new_token = RefreshToken(
            user_id=user.user_id,
            token_hash=_hash_refresh_token(new_raw_token),
            token_family_id=existing_token.token_family_id,
            created_at=now,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            created_by_ip=ip_address,
            user_agent=user_agent,
        )
        db.add(new_token)
        db.flush()

        existing_token.revoked_at = now
        existing_token.replaced_by_token_id = new_token.refresh_token_id
        existing_token.revocation_reason = "Rotated"
        db.commit()

        roles = get_user_role_names(user)
        access_token = create_access_token(subject=user.user_id, roles=roles)
        token_data = AuthTokenData(
            accessToken=access_token,
            user=build_auth_user_dto(user, roles=roles),
        )
        return token_data, new_raw_token

    @staticmethod
    # Revoke the active refresh token on user logout if present.
    def logout(
        db: Session,
        raw_refresh_token: str | None,
        *,
        request: Request | None = None,
    ) -> None:
        if not raw_refresh_token:
            return
        token_hash = _hash_refresh_token(raw_refresh_token)
        token_row = db.scalars(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).first()
        if token_row is not None and token_row.revoked_at is None:
            now = _utc_now_naive()
            token_row.revoked_at = now
            token_row.revocation_reason = "User logout"
            _write_audit_log(
                db,
                user_id=token_row.user_id,
                schema_name="auth",
                table_name="Users",
                record_id=token_row.user_id,
                action_type="LOGOUT",
                request=request,
            )
            db.commit()


class UserService:
    """Profile, address book, and location reference operations."""

    @staticmethod
    # Return the authenticated user's profile DTO.
    def get_profile(user: User) -> UserProfileDTO:
        return build_user_profile_dto(user)

    @staticmethod
    # Update mutable user profile fields with optional RowVersion concurrency check.
    def update_profile(
        db: Session,
        user: User,
        payload: UserProfileUpdateRequest,
        *,
        request: Request | None = None,
    ) -> UserProfileDTO:
        _verify_row_version(payload.rowVersion, user.row_version)

        old_values = {
            "firstName": user.first_name,
            "lastName": user.last_name,
            "phoneNumber": user.phone_number,
        }
        changed = False

        if "firstName" in payload.model_fields_set and payload.firstName is not None:
            user.first_name = payload.firstName.strip()
            changed = True
        if "lastName" in payload.model_fields_set and payload.lastName is not None:
            user.last_name = payload.lastName.strip()
            changed = True
        if "phoneNumber" in payload.model_fields_set:
            user.phone_number = payload.phoneNumber
            changed = True

        if changed:
            user.updated_at = _utc_now_naive()
            new_values = {
                "firstName": user.first_name,
                "lastName": user.last_name,
                "phoneNumber": user.phone_number,
            }
            _write_audit_log(
                db,
                user_id=user.user_id,
                schema_name="auth",
                table_name="Users",
                record_id=user.user_id,
                action_type="UPDATE",
                old_values=old_values,
                new_values=new_values,
                request=request,
            )
            db.commit()
            db.refresh(user)

        return build_user_profile_dto(user)

    @staticmethod
    # Fetch a single active address owned by the user together with district and state.
    def _get_address_row(
        db: Session,
        user_id: int,
        address_id: int,
    ) -> tuple[Address, District, State]:
        stmt = (
            select(Address, District, State)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(
                Address.address_id == address_id,
                Address.user_id == user_id,
                Address.is_active == True,  # noqa: E712
            )
        )
        row = db.execute(stmt).first()
        if row is None:
            raise AppException(
                code="ADDRESS_NOT_FOUND",
                message=f"Address {address_id} was not found",
                status_code=404,
            )
        return row[0], row[1], row[2]

    @staticmethod
    # List active addresses belonging to the authenticated user.
    def list_addresses(db: Session, user_id: int) -> AddressListData:
        stmt = (
            select(Address, District, State)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(
                Address.user_id == user_id,
                Address.is_active == True,  # noqa: E712
            )
            .order_by(Address.is_default.desc(), Address.address_id.desc())
        )
        rows = db.execute(stmt).all()
        items = [build_address_dto(addr, dist, state) for addr, dist, state in rows]
        return AddressListData(items=items)

    @staticmethod
    # Create a new active address for the user and enforce default exclusivity.
    def create_address(
        db: Session,
        user: User,
        payload: AddressCreateRequest,
        *,
        request: Request | None = None,
    ) -> AddressDTO:
        district_row = db.execute(
            select(District, State)
            .join(State, District.state_id == State.state_id)
            .where(
                District.district_id == payload.districtId,
                District.is_active == True,  # noqa: E712
                State.is_active == True,  # noqa: E712
            )
        ).first()
        if district_row is None:
            raise AppException(
                code="DISTRICT_NOT_FOUND",
                message=f"District {payload.districtId} was not found",
                status_code=404,
            )

        now = _utc_now_naive()
        if payload.isDefault:
            db.execute(
                update(Address)
                .where(
                    Address.user_id == user.user_id,
                    Address.is_active == True,  # noqa: E712
                    Address.is_default == True,  # noqa: E712
                )
                .values(is_default=False, updated_at=now)
            )

        address = Address(
            user_id=user.user_id,
            address_type=payload.addressType,
            address_line1=payload.addressLine1,
            address_line2=payload.addressLine2,
            village=payload.village,
            locality=payload.locality,
            district_id=payload.districtId,
            postal_code=payload.postalCode,
            latitude=payload.latitude,
            longitude=payload.longitude,
            is_default=payload.isDefault,
            is_active=True,
            created_at=now,
        )
        db.add(address)
        db.flush()

        _write_audit_log(
            db,
            user_id=user.user_id,
            schema_name="core",
            table_name="Addresses",
            record_id=address.address_id,
            action_type="INSERT",
            new_values={
                "addressType": address.address_type,
                "districtId": address.district_id,
                "postalCode": address.postal_code,
                "isDefault": bool(address.is_default),
            },
            request=request,
        )
        db.commit()
        db.refresh(address)

        district, state = district_row[0], district_row[1]
        return build_address_dto(address, district, state)

    @staticmethod
    # Update an existing user address with optional RowVersion check.
    def update_address(
        db: Session,
        user: User,
        address_id: int,
        payload: AddressUpdateRequest,
        *,
        request: Request | None = None,
    ) -> AddressDTO:
        address, _, _ = UserService._get_address_row(db, user.user_id, address_id)
        _verify_row_version(payload.rowVersion, address.row_version)

        now = _utc_now_naive()
        if "districtId" in payload.model_fields_set and payload.districtId is not None:
            district_exists = db.scalars(
                select(District).where(
                    District.district_id == payload.districtId,
                    District.is_active == True,  # noqa: E712
                )
            ).first()
            if district_exists is None:
                raise AppException(
                    code="DISTRICT_NOT_FOUND",
                    message=f"District {payload.districtId} was not found",
                    status_code=404,
                )
            address.district_id = payload.districtId

        if "isDefault" in payload.model_fields_set and payload.isDefault is True:
            db.execute(
                update(Address)
                .where(
                    Address.user_id == user.user_id,
                    Address.is_active == True,  # noqa: E712
                    Address.address_id != address_id,
                    Address.is_default == True,  # noqa: E712
                )
                .values(is_default=False, updated_at=now)
            )
            address.is_default = True
        elif "isDefault" in payload.model_fields_set and payload.isDefault is False:
            address.is_default = False

        if "addressType" in payload.model_fields_set and payload.addressType is not None:
            address.address_type = payload.addressType
        if "addressLine1" in payload.model_fields_set and payload.addressLine1 is not None:
            address.address_line1 = payload.addressLine1
        if "addressLine2" in payload.model_fields_set:
            address.address_line2 = payload.addressLine2
        if "village" in payload.model_fields_set:
            address.village = payload.village
        if "locality" in payload.model_fields_set:
            address.locality = payload.locality
        if "postalCode" in payload.model_fields_set and payload.postalCode is not None:
            address.postal_code = payload.postalCode
        if "latitude" in payload.model_fields_set and "longitude" in payload.model_fields_set:
            address.latitude = payload.latitude
            address.longitude = payload.longitude

        address.updated_at = now
        _write_audit_log(
            db,
            user_id=user.user_id,
            schema_name="core",
            table_name="Addresses",
            record_id=address.address_id,
            action_type="UPDATE",
            new_values={
                "addressType": address.address_type,
                "districtId": address.district_id,
                "postalCode": address.postal_code,
                "isDefault": bool(address.is_default),
            },
            request=request,
        )
        db.commit()
        db.refresh(address)

        refreshed_addr, district, state = UserService._get_address_row(
            db, user.user_id, address.address_id
        )
        return build_address_dto(refreshed_addr, district, state)

    @staticmethod
    # Soft-delete a user address while preserving historical foreign-key references.
    def delete_address(
        db: Session,
        user: User,
        address_id: int,
        *,
        request: Request | None = None,
    ) -> None:
        address, _, _ = UserService._get_address_row(db, user.user_id, address_id)
        now = _utc_now_naive()
        address.is_active = False
        address.is_default = False
        address.updated_at = now

        _write_audit_log(
            db,
            user_id=user.user_id,
            schema_name="core",
            table_name="Addresses",
            record_id=address.address_id,
            action_type="DELETE",
            old_values={"isActive": True},
            new_values={"isActive": False},
            request=request,
        )
        db.commit()

    @staticmethod
    # List active states and union territories ordered alphabetically.
    def list_states(db: Session) -> StateListData:
        states = db.scalars(
            select(State)
            .where(State.is_active == True)  # noqa: E712
            .order_by(State.state_name.asc())
        ).all()
        items = [
            StateDTO(
                stateId=state.state_id,
                stateCode=state.state_code,
                stateName=state.state_name,
                stateType=state.state_type,
            )
            for state in states
        ]
        return StateListData(items=items)

    @staticmethod
    # List active districts, optionally filtered by stateId.
    def list_districts(db: Session, state_id: int | None = None) -> DistrictListData:
        stmt = select(District).where(District.is_active == True)  # noqa: E712
        if state_id is not None:
            stmt = stmt.where(District.state_id == state_id)
        stmt = stmt.order_by(District.district_name.asc())
        districts = db.scalars(stmt).all()
        items = [
            DistrictDTO(
                districtId=district.district_id,
                stateId=district.state_id,
                districtCode=district.district_code,
                districtName=district.district_name,
            )
            for district in districts
        ]
        return DistrictListData(items=items)
