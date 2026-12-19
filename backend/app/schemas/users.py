from __future__ import annotations

from decimal import Decimal
import re

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.auth import normalize_phone_number

_ALLOWED_ADDRESS_TYPES = {"HOME", "BUSINESS", "PICKUP", "DELIVERY", "BILLING", "OTHER"}
_POSTAL_CODE_PATTERN = re.compile(r"^[0-9]{5,10}$")


# Validate address type against SQL Server CK_Addresses_AddressType values.
def _validate_address_type_value(value: str) -> str:
    normalized = value.strip().upper()
    if normalized not in _ALLOWED_ADDRESS_TYPES:
        allowed = ", ".join(sorted(_ALLOWED_ADDRESS_TYPES))
        raise PydanticCustomError(
            "invalid_address_type",
            "addressType must be one of: {allowed}",
            {"allowed": allowed},
        )
    return normalized


# Validate postal code against SQL Server CK_Addresses_PostalCode constraints.
def _validate_postal_code_value(value: str) -> str:
    cleaned = value.strip()
    if not _POSTAL_CODE_PATTERN.fullmatch(cleaned):
        raise PydanticCustomError(
            "invalid_postal_code",
            "postalCode must contain 5 to 10 numeric digits",
        )
    return cleaned


class UserProfileDTO(BaseModel):
    """Authenticated user profile representation."""

    userId: int
    firstName: str
    lastName: str
    email: str
    phoneNumber: str | None = None
    roles: list[str]
    isEmailVerified: bool
    isActive: bool
    createdAt: str | None = None
    lastLoginAt: str | None = None
    rowVersion: str


class UserProfileUpdateRequest(BaseModel):
    """Partial update payload for the authenticated user's profile."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    firstName: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("firstName", "FirstName", "first_name"),
    )
    lastName: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("lastName", "LastName", "last_name"),
    )
    phoneNumber: str | None = Field(
        default=None,
        max_length=20,
        validation_alias=AliasChoices("phoneNumber", "PhoneNumber", "phone_number", "phone"),
    )
    rowVersion: str | None = Field(
        default=None,
        validation_alias=AliasChoices("rowVersion", "RowVersion", "row_version"),
    )

    @field_validator("phoneNumber")
    @classmethod
    # Validate and normalize optional profile phone number.
    def _validate_phone(cls, value: str | None) -> str | None:
        return normalize_phone_number(value)


class AddressDTO(BaseModel):
    """User address DTO enriched with district and state metadata."""

    addressId: int
    userId: int
    addressType: str
    addressLine1: str
    addressLine2: str | None = None
    village: str | None = None
    locality: str | None = None
    districtId: int
    districtName: str
    stateId: int
    stateName: str
    postalCode: str
    latitude: float | None = None
    longitude: float | None = None
    isDefault: bool
    isActive: bool
    rowVersion: str


class AddressCreateRequest(BaseModel):
    """Payload to create a new address for the authenticated user."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    addressType: str = Field(
        default="HOME",
        validation_alias=AliasChoices("addressType", "AddressType", "address_type"),
    )
    addressLine1: str = Field(
        ...,
        min_length=1,
        max_length=200,
        validation_alias=AliasChoices("addressLine1", "AddressLine1", "address_line1"),
    )
    addressLine2: str | None = Field(
        default=None,
        max_length=200,
        validation_alias=AliasChoices("addressLine2", "AddressLine2", "address_line2"),
    )
    village: str | None = Field(
        default=None,
        max_length=100,
        validation_alias=AliasChoices("village", "Village"),
    )
    locality: str | None = Field(
        default=None,
        max_length=100,
        validation_alias=AliasChoices("locality", "Locality"),
    )
    districtId: int = Field(
        ...,
        ge=1,
        validation_alias=AliasChoices("districtId", "DistrictId", "district_id"),
    )
    postalCode: str = Field(
        ...,
        min_length=5,
        max_length=10,
        validation_alias=AliasChoices("postalCode", "PostalCode", "postal_code"),
    )
    latitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-90"),
        le=Decimal("90"),
        validation_alias=AliasChoices("latitude", "Latitude"),
    )
    longitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-180"),
        le=Decimal("180"),
        validation_alias=AliasChoices("longitude", "Longitude"),
    )
    isDefault: bool = Field(
        default=False,
        validation_alias=AliasChoices("isDefault", "IsDefault", "is_default"),
    )

    @field_validator("addressType")
    @classmethod
    # Validate address type against supported enum values.
    def _validate_type(cls, value: str) -> str:
        return _validate_address_type_value(value)

    @field_validator("postalCode")
    @classmethod
    # Validate numeric postal code format.
    def _validate_postal(cls, value: str) -> str:
        return _validate_postal_code_value(value)

    @model_validator(mode="after")
    # Enforce paired latitude/longitude presence matching SQL Server constraint.
    def _validate_coordinates(self) -> AddressCreateRequest:
        if (self.latitude is None) != (self.longitude is None):
            raise PydanticCustomError(
                "invalid_coordinates",
                "latitude and longitude must either both be provided or both be null",
            )
        return self


class AddressUpdateRequest(BaseModel):
    """Partial update payload for an existing user address."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    addressType: str | None = Field(
        default=None,
        validation_alias=AliasChoices("addressType", "AddressType", "address_type"),
    )
    addressLine1: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        validation_alias=AliasChoices("addressLine1", "AddressLine1", "address_line1"),
    )
    addressLine2: str | None = Field(
        default=None,
        max_length=200,
        validation_alias=AliasChoices("addressLine2", "AddressLine2", "address_line2"),
    )
    village: str | None = Field(
        default=None,
        max_length=100,
        validation_alias=AliasChoices("village", "Village"),
    )
    locality: str | None = Field(
        default=None,
        max_length=100,
        validation_alias=AliasChoices("locality", "Locality"),
    )
    districtId: int | None = Field(
        default=None,
        ge=1,
        validation_alias=AliasChoices("districtId", "DistrictId", "district_id"),
    )
    postalCode: str | None = Field(
        default=None,
        min_length=5,
        max_length=10,
        validation_alias=AliasChoices("postalCode", "PostalCode", "postal_code"),
    )
    latitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-90"),
        le=Decimal("90"),
        validation_alias=AliasChoices("latitude", "Latitude"),
    )
    longitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-180"),
        le=Decimal("180"),
        validation_alias=AliasChoices("longitude", "Longitude"),
    )
    isDefault: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("isDefault", "IsDefault", "is_default"),
    )
    rowVersion: str | None = Field(
        default=None,
        validation_alias=AliasChoices("rowVersion", "RowVersion", "row_version"),
    )

    @field_validator("addressType")
    @classmethod
    # Validate optional address type update.
    def _validate_type(cls, value: str | None) -> str | None:
        return None if value is None else _validate_address_type_value(value)

    @field_validator("postalCode")
    @classmethod
    # Validate optional postal code update.
    def _validate_postal(cls, value: str | None) -> str | None:
        return None if value is None else _validate_postal_code_value(value)

    @model_validator(mode="after")
    # Enforce paired latitude/longitude updates when coordinates are supplied.
    def _validate_coordinates(self) -> AddressUpdateRequest:
        lat_set = "latitude" in self.model_fields_set
        lon_set = "longitude" in self.model_fields_set
        if lat_set != lon_set or (lat_set and ((self.latitude is None) != (self.longitude is None))):
            raise PydanticCustomError(
                "invalid_coordinates",
                "latitude and longitude must either both be provided or both be null",
            )
        return self


class AddressListData(BaseModel):
    """Wrapper list of active user addresses."""

    items: list[AddressDTO]


class StateDTO(BaseModel):
    """Active Indian state or union territory DTO."""

    stateId: int
    stateCode: str
    stateName: str
    stateType: str


class StateListData(BaseModel):
    """Wrapper list of active states."""

    items: list[StateDTO]


class DistrictDTO(BaseModel):
    """Active district DTO belonging to a state."""

    districtId: int
    stateId: int
    districtCode: str | None = None
    districtName: str


class DistrictListData(BaseModel):
    """Wrapper list of active districts."""

    items: list[DistrictDTO]
