from __future__ import annotations

import re

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator
from pydantic_core import PydanticCustomError

_PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")
_INDIAN_MOBILE_PATTERN = re.compile(r"^[6-9]\d{9}$")

_REGISTRATION_ROLE_MAP: dict[str, str] = {
    "farmer": "Farmer",
    "renter": "Farmer",
    "equipmentowner": "EquipmentOwner",
    "equipment_owner": "EquipmentOwner",
    "owner": "EquipmentOwner",
}


# Normalize and validate optional E.164 phone numbers for SQL Server constraints.
def normalize_phone_number(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"[\s\-()]", "", value.strip())
    if not cleaned:
        return None
    if _INDIAN_MOBILE_PATTERN.fullmatch(cleaned):
        cleaned = f"+91{cleaned}"
    if not _PHONE_PATTERN.fullmatch(cleaned):
        raise PydanticCustomError(
            "invalid_phone_number",
            "Phone number must be in E.164 format, e.g. +919876543210",
        )
    return cleaned


class RegisterRequest(BaseModel):
    """Registration payload for creating a Farmer or EquipmentOwner account."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    firstName: str = Field(
        ...,
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("firstName", "FirstName", "first_name"),
    )
    lastName: str = Field(
        ...,
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("lastName", "LastName", "last_name"),
    )
    email: EmailStr = Field(..., max_length=320)
    password: str = Field(..., min_length=8, max_length=128)
    phoneNumber: str | None = Field(
        default=None,
        max_length=20,
        validation_alias=AliasChoices("phoneNumber", "PhoneNumber", "phone_number", "phone"),
    )
    role: str = Field(default="Farmer", max_length=50)

    @field_validator("phoneNumber")
    @classmethod
    # Validate and normalize optional registration phone number.
    def _validate_phone(cls, value: str | None) -> str | None:
        return normalize_phone_number(value)

    @field_validator("role")
    @classmethod
    # Map registration role aliases onto Farmer or EquipmentOwner.
    def _validate_role(cls, value: str) -> str:
        mapped = _REGISTRATION_ROLE_MAP.get(value.strip().lower())
        if mapped is None:
            raise PydanticCustomError(
                "invalid_role",
                "Role must be 'Farmer' (or 'renter') or 'EquipmentOwner' (or 'owner')",
            )
        return mapped


class LoginRequest(BaseModel):
    """Email and password credentials for user login."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    email: EmailStr = Field(..., max_length=320)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    """Optional JSON body fallback carrying a refresh token."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    refreshToken: str | None = Field(
        default=None,
        min_length=1,
        validation_alias=AliasChoices("refreshToken", "refresh_token"),
    )


class AuthUserDTO(BaseModel):
    """Authenticated user summary returned in auth responses and /auth/me."""

    userId: int
    firstName: str
    lastName: str
    email: str
    phoneNumber: str | None = None
    roles: list[str]
    isEmailVerified: bool


class AuthTokenData(BaseModel):
    """Access token envelope payload returned on register, login, and refresh."""

    accessToken: str
    tokenType: str = "bearer"
    user: AuthUserDTO
