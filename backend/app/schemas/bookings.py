from __future__ import annotations

from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator

from app.schemas.marketplace import PaginationMeta


class BookingCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    equipment_id: int = Field(..., gt=0, validation_alias=AliasChoices("equipmentId", "equipment_id"))
    start_at: datetime = Field(..., validation_alias=AliasChoices("startAt", "start_at"))
    end_at: datetime = Field(..., validation_alias=AliasChoices("endAt", "end_at"))
    pickup_address_id: int | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("pickupAddressId", "pickup_address_id"),
    )
    delivery_address_id: int | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("deliveryAddressId", "delivery_address_id"),
    )
    renter_notes: str | None = Field(
        default=None,
        max_length=1000,
        validation_alias=AliasChoices("renterNotes", "renter_notes"),
    )

    @model_validator(mode="after")
    # Validate that endAt is strictly later than startAt.
    def _validate_dates(self) -> BookingCreateRequest:
        if self.end_at <= self.start_at:
            raise ValueError("endAt must be strictly after startAt")
        return self


class BookingActionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra="forbid")

    reason: str | None = Field(
        default=None,
        max_length=500,
        validation_alias=AliasChoices("reason", "changeReason", "cancellationReason"),
    )


class BookingChargeItem(BaseModel):
    BookingChargeId: int
    ChargeType: str
    Description: str | None = None
    Quantity: float
    UnitPrice: float
    Amount: float
    IsRefundable: bool


class BookingStatusHistoryItem(BaseModel):
    BookingStatusHistoryId: int
    PreviousStatus: str | None = None
    NewStatus: str
    ChangedBy: int | None = None
    ChangeReason: str | None = None
    ChangedAt: str


class BookingSummaryItem(BaseModel):
    BookingId: int
    BookingNumber: str
    EquipmentId: int
    EquipmentName: str
    EquipmentSlug: str | None = None
    CategoryName: str | None = None
    ImageUrl: str | None = None
    RenterId: int
    RenterName: str
    OwnerId: int
    OwnerName: str
    LocationLabel: str | None = None
    StartAt: str
    EndAt: str
    ActualReturnAt: str | None = None
    RentalDays: int
    RentalPricePerDay: float
    SecurityDeposit: float
    SubTotal: float
    TotalAmount: float
    CurrencyCode: str
    Status: str
    RenterNotes: str | None = None
    CancellationReason: str | None = None
    CancelledAt: str | None = None
    CreatedAt: str
    UpdatedAt: str | None = None
    RowVersion: str | None = None


class BookingDetail(BookingSummaryItem):
    PickupAddressId: int | None = None
    DeliveryAddressId: int | None = None
    Charges: list[BookingChargeItem] = []
    StatusHistory: list[BookingStatusHistoryItem] = []


class BookingListData(BaseModel):
    items: list[BookingSummaryItem]
    pagination: PaginationMeta


class MonthlySeriesItem(BaseModel):
    month: str
    label: str
    bookingsCount: int
    amount: float
    totalAmount: float


class TopEquipmentItem(BaseModel):
    equipmentId: int
    equipmentName: str
    bookingsCount: int
    earnings: float


class TopCategoryItem(BaseModel):
    categoryId: int
    categoryName: str
    bookingsCount: int
    spend: float


class OwnerAnalyticsData(BaseModel):
    totalBookings: int
    completedBookings: int
    activeBookings: int
    totalEarnings: float
    grossVolume: float
    pendingEarnings: float
    statusCounts: dict[str, int]
    monthlySeries: list[MonthlySeriesItem]
    topEquipment: list[TopEquipmentItem]


class FarmerAnalyticsData(BaseModel):
    totalBookings: int
    completedBookings: int
    activeBookings: int
    totalSpend: float
    totalPaidWithDeposits: float
    activeSpend: float
    statusCounts: dict[str, int]
    monthlySeries: list[MonthlySeriesItem]
    topCategories: list[TopCategoryItem]
