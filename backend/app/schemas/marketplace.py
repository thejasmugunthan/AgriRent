from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator


class ResponseMeta(BaseModel):
    requestId: str | None = None


class PaginationMeta(BaseModel):
    page: int
    pageSize: int
    totalItems: int
    totalPages: int
    hasNextPage: bool
    hasPrevPage: bool


class CategoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    CategoryId: int
    CategoryName: str
    CategorySlug: str
    Description: str | None = None
    ParentCategoryId: int | None = None
    equipmentCount: int = 0


class CategoryListData(BaseModel):
    items: list[CategoryItem]


class EquipmentImageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    EquipmentImageId: int
    ImageUrl: str
    AltText: str | None = None
    DisplayOrder: int
    IsPrimary: bool


class EquipmentListItem(BaseModel):
    EquipmentId: int
    EquipmentName: str
    Slug: str
    Brand: str | None = None
    Model: str | None = None
    Condition: str
    CategoryId: int
    CategoryName: str
    CategorySlug: str
    DistrictName: str | None = None
    StateName: str | None = None
    LocationLabel: str
    OwnerId: int
    OwnerName: str
    OwnerVerified: bool
    RentalPricePerDay: float
    SecurityDeposit: float
    MinimumRentalDays: int
    MaximumRentalDays: int | None = None
    Status: str
    IsAvailable: bool
    ImageUrl: str | None = None
    AverageRating: float | None = None
    ReviewCount: int = 0


class EquipmentDetail(EquipmentListItem):
    Description: str
    ManufacturingYear: int | None = None
    Images: list[EquipmentImageItem] = []
    AddressId: int | None = None
    AddressLine1: str | None = None
    Locality: str | None = None
    Village: str | None = None
    PostalCode: str | None = None
    DistrictId: int | None = None
    StateId: int | None = None
    RowVersion: str | None = None
    CreatedAt: str | None = None
    PublishedAt: str | None = None


class EquipmentListData(BaseModel):
    items: list[EquipmentListItem]
    pagination: PaginationMeta


class OwnerEquipmentListData(BaseModel):
    items: list[EquipmentDetail]


class EquipmentCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    category_id: int = Field(..., gt=0, validation_alias=AliasChoices("categoryId", "category_id"))
    equipment_name: str = Field(
        ...,
        min_length=1,
        max_length=150,
        validation_alias=AliasChoices("equipmentName", "equipment_name"),
    )
    description: str = Field(..., min_length=1, max_length=5000)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    manufacturing_year: int | None = Field(
        default=None,
        ge=1900,
        le=2100,
        validation_alias=AliasChoices("manufacturingYear", "manufacturing_year"),
    )
    condition: Literal["NEW", "EXCELLENT", "GOOD", "FAIR"] = "GOOD"
    rental_price_per_day: Decimal = Field(
        ...,
        gt=Decimal("0.00"),
        validation_alias=AliasChoices("rentalPricePerDay", "rental_price_per_day"),
    )
    security_deposit: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        validation_alias=AliasChoices("securityDeposit", "security_deposit"),
    )
    minimum_rental_days: int = Field(
        default=1,
        ge=1,
        validation_alias=AliasChoices("minimumRentalDays", "minimum_rental_days"),
    )
    maximum_rental_days: int | None = Field(
        default=None,
        ge=1,
        validation_alias=AliasChoices("maximumRentalDays", "maximum_rental_days"),
    )
    status: Literal["DRAFT", "PENDING_APPROVAL", "PUBLISHED", "UNAVAILABLE"] = "PUBLISHED"

    address_id: int | None = Field(default=None, gt=0, validation_alias=AliasChoices("addressId", "address_id"))
    address_type: Literal["HOME", "BUSINESS", "PICKUP", "DELIVERY", "BILLING", "OTHER"] = Field(
        default="BUSINESS",
        validation_alias=AliasChoices("addressType", "address_type"),
    )
    district_id: int | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("districtId", "district_id"),
    )
    address_line1: str | None = Field(
        default=None,
        max_length=200,
        validation_alias=AliasChoices("addressLine1", "address_line1"),
    )
    address_line2: str | None = Field(
        default=None,
        max_length=200,
        validation_alias=AliasChoices("addressLine2", "address_line2"),
    )
    village: str | None = Field(default=None, max_length=100)
    locality: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(
        default=None,
        max_length=10,
        validation_alias=AliasChoices("postalCode", "postal_code"),
    )

    @field_validator("condition", "status", "address_type", mode="before")
    # Normalize uppercase enum strings before literal validation.
    def _uppercase_enums(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    # Validate rental day bounds and postal code format when provided.
    def _validate_equipment_bounds(self) -> EquipmentCreateRequest:
        if self.maximum_rental_days is not None and self.maximum_rental_days < self.minimum_rental_days:
            raise ValueError("maximumRentalDays must be greater than or equal to minimumRentalDays")
        if self.postal_code is not None and (
            len(self.postal_code) < 5 or len(self.postal_code) > 10 or not self.postal_code.isdigit()
        ):
            raise ValueError("postalCode must be 5 to 10 numeric digits")
        return self


class EquipmentUpdateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    category_id: int | None = Field(default=None, gt=0, validation_alias=AliasChoices("categoryId", "category_id"))
    address_id: int | None = Field(default=None, gt=0, validation_alias=AliasChoices("addressId", "address_id"))
    equipment_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        validation_alias=AliasChoices("equipmentName", "equipment_name"),
    )
    description: str | None = Field(default=None, min_length=1, max_length=5000)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    manufacturing_year: int | None = Field(
        default=None,
        ge=1900,
        le=2100,
        validation_alias=AliasChoices("manufacturingYear", "manufacturing_year"),
    )
    condition: Literal["NEW", "EXCELLENT", "GOOD", "FAIR"] | None = None
    rental_price_per_day: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        validation_alias=AliasChoices("rentalPricePerDay", "rental_price_per_day"),
    )
    security_deposit: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        validation_alias=AliasChoices("securityDeposit", "security_deposit"),
    )
    minimum_rental_days: int | None = Field(
        default=None,
        ge=1,
        validation_alias=AliasChoices("minimumRentalDays", "minimum_rental_days"),
    )
    maximum_rental_days: int | None = Field(
        default=None,
        ge=1,
        validation_alias=AliasChoices("maximumRentalDays", "maximum_rental_days"),
    )
    status: Literal["DRAFT", "PENDING_APPROVAL", "PUBLISHED", "UNAVAILABLE", "ARCHIVED"] | None = None
    row_version: str | None = Field(
        default=None,
        validation_alias=AliasChoices("rowVersion", "row_version", "version"),
    )

    @field_validator("condition", "status", mode="before")
    # Normalize optional uppercase enum strings before literal validation.
    def _uppercase_optional_enums(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class EquipmentImageCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    image_url: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        validation_alias=AliasChoices("imageUrl", "image_url"),
    )
    storage_key: str = Field(
        ...,
        min_length=1,
        max_length=500,
        validation_alias=AliasChoices("storageKey", "storage_key"),
    )
    alt_text: str | None = Field(
        default=None,
        max_length=250,
        validation_alias=AliasChoices("altText", "alt_text"),
    )
    display_order: int = Field(
        default=0,
        ge=0,
        validation_alias=AliasChoices("displayOrder", "display_order"),
    )
    is_primary: bool = Field(
        default=False,
        validation_alias=AliasChoices("isPrimary", "is_primary"),
    )


class AvailabilityBlockItem(BaseModel):
    AvailabilityBlockId: int
    EquipmentId: int
    StartAt: str
    EndAt: str
    BlockType: str
    Reason: str | None = None
    CreatedAt: str | None = None


class BookingRangeItem(BaseModel):
    BookingId: int
    StartAt: str
    EndAt: str
    Status: str


class EquipmentAvailabilityData(BaseModel):
    EquipmentId: int
    blocks: list[AvailabilityBlockItem]
    bookedRanges: list[BookingRangeItem]


class AvailabilityBlockCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    start_at: datetime = Field(..., validation_alias=AliasChoices("startAt", "start_at"))
    end_at: datetime = Field(..., validation_alias=AliasChoices("endAt", "end_at"))
    block_type: Literal["OWNER_BLOCK", "MAINTENANCE", "OTHER"] = Field(
        default="MAINTENANCE",
        validation_alias=AliasChoices("blockType", "block_type"),
    )
    reason: str | None = Field(default=None, max_length=250)

    @field_validator("block_type", mode="before")
    # Normalize block type enum strings to uppercase.
    def _uppercase_block_type(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class FeaturedReviewItem(BaseModel):
    reviewId: str
    reviewerName: str
    locationLabel: str
    equipmentName: str | None = None
    rating: int
    title: str | None = None
    comment: str
    createdAt: str | None = None


class FeaturedReviewsData(BaseModel):
    items: list[FeaturedReviewItem]


class ReviewCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    booking_id: int | None = Field(default=None, gt=0, validation_alias=AliasChoices("bookingId", "booking_id"))
    equipment_id: int | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("equipmentId", "equipment_id"),
    )
    rating: int = Field(..., ge=1, le=5)
    review_title: str | None = Field(
        default=None,
        max_length=150,
        validation_alias=AliasChoices("reviewTitle", "review_title", "title"),
    )
    review_comment: str | None = Field(
        default=None,
        max_length=2000,
        validation_alias=AliasChoices("reviewComment", "review_comment", "comment", "review"),
    )

    @model_validator(mode="after")
    # Require either bookingId or equipmentId when submitting a review.
    def _require_target(self) -> ReviewCreateRequest:
        if self.booking_id is None and self.equipment_id is None:
            raise ValueError("Either bookingId or equipmentId must be provided")
        return self


class ReviewItem(BaseModel):
    reviewId: int
    bookingId: int
    equipmentId: int
    reviewerId: int
    revieweeId: int
    rating: int
    title: str | None = None
    comment: str | None = None
    isVerified: bool
    isVisible: bool
    createdAt: str | None = None


class PricingEstimateChargeInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    charge_type: Literal["DELIVERY", "PICKUP", "SERVICE_FEE", "DISCOUNT", "OTHER"] = Field(
        ...,
        validation_alias=AliasChoices("chargeType", "charge_type"),
        serialization_alias="chargeType",
    )
    description: str = Field(..., min_length=1, max_length=200)
    amount: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("1000000.00"))


class PricingEstimateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    equipment_id: int | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("equipmentId", "equipment_id"),
        serialization_alias="equipmentId",
    )
    rental_price_per_day: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        validation_alias=AliasChoices("rentalPricePerDay", "rental_price_per_day"),
        serialization_alias="rentalPricePerDay",
    )
    security_deposit: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        validation_alias=AliasChoices("securityDeposit", "security_deposit"),
        serialization_alias="securityDeposit",
    )
    rental_days: int | None = Field(
        default=None,
        ge=1,
        le=365,
        validation_alias=AliasChoices("rentalDays", "rental_days"),
        serialization_alias="rentalDays",
    )
    start_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("startAt", "start_at"),
        serialization_alias="startAt",
    )
    end_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("endAt", "end_at"),
        serialization_alias="endAt",
    )
    booking_charges: list[PricingEstimateChargeInput] = Field(
        default_factory=list,
        validation_alias=AliasChoices("bookingCharges", "booking_charges"),
        serialization_alias="bookingCharges",
    )
    include_tax: bool = Field(
        default=True,
        validation_alias=AliasChoices("includeTax", "include_tax"),
        serialization_alias="includeTax",
    )

    @model_validator(mode="after")
    # Validate pricing input combinations before proxying to intelligence service.
    def _validate_pricing_inputs(self) -> PricingEstimateRequest:
        if self.equipment_id is None and self.rental_price_per_day is None:
            raise ValueError("Either equipmentId or rentalPricePerDay must be provided")
        if self.start_at is not None or self.end_at is not None:
            if self.start_at is None or self.end_at is None:
                raise ValueError("Both startAt and endAt are required when specifying dates")
            if self.end_at <= self.start_at:
                raise ValueError("endAt must be strictly after startAt")
        elif self.rental_days is None:
            raise ValueError("Either rentalDays or startAt/endAt must be provided")
        return self
