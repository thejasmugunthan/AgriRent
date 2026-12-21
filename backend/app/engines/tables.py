from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Unicode,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class IntelligenceBase(DeclarativeBase):
    """Isolated read-only SQLAlchemy metadata for in-process intelligence engines.

    Using a separate DeclarativeBase avoids colliding with Backend/app/models/
    table definitions in the primary MetaData registry.
    """


class State(IntelligenceBase):
    __tablename__ = "States"
    __table_args__ = {"schema": "core"}

    StateId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    StateCode: Mapped[str] = mapped_column(String(10), nullable=False)
    StateName: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    StateType: Mapped[str] = mapped_column(String(20), nullable=False)
    IsActive: Mapped[bool] = mapped_column(Boolean, nullable=False)


class District(IntelligenceBase):
    __tablename__ = "Districts"
    __table_args__ = {"schema": "core"}

    DistrictId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    StateId: Mapped[int] = mapped_column(BigInteger, ForeignKey("core.States.StateId"), nullable=False)
    DistrictCode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    DistrictName: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    IsActive: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Address(IntelligenceBase):
    __tablename__ = "Addresses"
    __table_args__ = {"schema": "core"}

    AddressId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    UserId: Mapped[int] = mapped_column(BigInteger, nullable=False)
    AddressType: Mapped[str] = mapped_column(String(30), nullable=False)
    AddressLine1: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    AddressLine2: Mapped[str | None] = mapped_column(Unicode(200), nullable=True)
    Village: Mapped[str | None] = mapped_column(Unicode(100), nullable=True)
    Locality: Mapped[str | None] = mapped_column(Unicode(100), nullable=True)
    DistrictId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("core.Districts.DistrictId"), nullable=False
    )
    PostalCode: Mapped[str] = mapped_column(String(10), nullable=False)
    Latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    Longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    IsDefault: Mapped[bool] = mapped_column(Boolean, nullable=False)
    IsActive: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Crop(IntelligenceBase):
    __tablename__ = "Crops"
    __table_args__ = {"schema": "agri"}

    CropId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    CropName: Mapped[str] = mapped_column(Unicode(120), nullable=False)
    ScientificName: Mapped[str | None] = mapped_column(Unicode(150), nullable=True)
    CropType: Mapped[str] = mapped_column(String(40), nullable=False)
    Description: Mapped[str | None] = mapped_column(Unicode(1000), nullable=True)
    IsActive: Mapped[bool] = mapped_column(Boolean, nullable=False)


class CropOperation(IntelligenceBase):
    __tablename__ = "CropOperations"
    __table_args__ = {"schema": "agri"}

    CropOperationId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    CropId: Mapped[int] = mapped_column(BigInteger, ForeignKey("agri.Crops.CropId"), nullable=False)
    OperationName: Mapped[str] = mapped_column(Unicode(120), nullable=False)
    OperationCode: Mapped[str] = mapped_column(String(50), nullable=False)
    Description: Mapped[str | None] = mapped_column(Unicode(1000), nullable=True)
    SequenceOrder: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    IsActive: Mapped[bool] = mapped_column(Boolean, nullable=False)


class EquipmentCategory(IntelligenceBase):
    __tablename__ = "EquipmentCategories"
    __table_args__ = {"schema": "market"}

    CategoryId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ParentCategoryId: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("market.EquipmentCategories.CategoryId"), nullable=True
    )
    CategoryName: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    CategorySlug: Mapped[str] = mapped_column(String(120), nullable=False)
    Description: Mapped[str | None] = mapped_column(Unicode(500), nullable=True)
    IsActive: Mapped[bool] = mapped_column(Boolean, nullable=False)


class OperationEquipmentCategory(IntelligenceBase):
    __tablename__ = "OperationEquipmentCategories"
    __table_args__ = {"schema": "agri"}

    OperationEquipmentCategoryId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    CropOperationId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("agri.CropOperations.CropOperationId"), nullable=False
    )
    CategoryId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("market.EquipmentCategories.CategoryId"), nullable=False
    )
    IsRecommended: Mapped[bool] = mapped_column(Boolean, nullable=False)
    Priority: Mapped[int] = mapped_column(SmallInteger, nullable=False)


class Equipment(IntelligenceBase):
    __tablename__ = "Equipment"
    __table_args__ = {"schema": "market"}

    EquipmentId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    OwnerId: Mapped[int] = mapped_column(BigInteger, nullable=False)
    CategoryId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("market.EquipmentCategories.CategoryId"), nullable=False
    )
    AddressId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("core.Addresses.AddressId"), nullable=False
    )
    EquipmentName: Mapped[str] = mapped_column(Unicode(150), nullable=False)
    Slug: Mapped[str] = mapped_column(String(180), nullable=False)
    Description: Mapped[str] = mapped_column(Unicode(4000), nullable=False)
    Brand: Mapped[str | None] = mapped_column(Unicode(100), nullable=True)
    Model: Mapped[str | None] = mapped_column(Unicode(100), nullable=True)
    ManufacturingYear: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    Condition: Mapped[str] = mapped_column(String(30), nullable=False)
    RentalPricePerDay: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    SecurityDeposit: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    MinimumRentalDays: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    MaximumRentalDays: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    RentalModel: Mapped[str] = mapped_column(String(20), nullable=False, default="DAILY")
    RentalPricePerHour: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    MinimumRentalHours: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    MaximumRentalHours: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    DriverIncluded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    FuelIncluded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    TransportationIncluded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    AdditionalHourlyCharge: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00")
    )
    TransportationCharge: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00")
    )
    FuelCharge: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00")
    )
    ServiceArea: Mapped[str | None] = mapped_column(Unicode(250), nullable=True)
    OperatingHoursStart: Mapped[str | None] = mapped_column(String(5), nullable=True)
    OperatingHoursEnd: Mapped[str | None] = mapped_column(String(5), nullable=True)
    AvailableWeekdays: Mapped[str | None] = mapped_column(String(50), nullable=True)
    BookingNoticeHours: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    Status: Mapped[str] = mapped_column(String(30), nullable=False)
    IsVerified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    PublishedAt: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class EquipmentImage(IntelligenceBase):
    __tablename__ = "EquipmentImages"
    __table_args__ = {"schema": "market"}

    EquipmentImageId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    EquipmentId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("market.Equipment.EquipmentId"), nullable=False
    )
    ImageUrl: Mapped[str] = mapped_column(Unicode(1000), nullable=False)
    AltText: Mapped[str | None] = mapped_column(Unicode(250), nullable=True)
    DisplayOrder: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    IsPrimary: Mapped[bool] = mapped_column(Boolean, nullable=False)


class EquipmentAvailabilityBlock(IntelligenceBase):
    __tablename__ = "EquipmentAvailabilityBlocks"
    __table_args__ = {"schema": "market"}

    AvailabilityBlockId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    EquipmentId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("market.Equipment.EquipmentId"), nullable=False
    )
    StartAt: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    EndAt: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    BlockType: Mapped[str] = mapped_column(String(30), nullable=False)
    Reason: Mapped[str | None] = mapped_column(Unicode(250), nullable=True)


class Booking(IntelligenceBase):
    __tablename__ = "Bookings"
    __table_args__ = {"schema": "booking"}

    BookingId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    BookingNumber: Mapped[str] = mapped_column(String(40), nullable=False)
    EquipmentId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("market.Equipment.EquipmentId"), nullable=False
    )
    RenterId: Mapped[int] = mapped_column(BigInteger, nullable=False)
    StartAt: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    EndAt: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    RentalDays: Mapped[int] = mapped_column(Integer, nullable=False)
    RentalType: Mapped[str] = mapped_column(String(20), nullable=False, default="DAILY")
    RentalHours: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    HourlyRate: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    DriverIncluded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    HoldExpiresAt: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    RentalPricePerDay: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    SecurityDeposit: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    SubTotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    TotalAmount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    Status: Mapped[str] = mapped_column(String(30), nullable=False)


class Review(IntelligenceBase):
    __tablename__ = "Reviews"
    __table_args__ = {"schema": "engagement"}

    ReviewId: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    BookingId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("booking.Bookings.BookingId"), nullable=False
    )
    EquipmentId: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("market.Equipment.EquipmentId"), nullable=False
    )
    Rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    IsVerified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    IsVisible: Mapped[bool] = mapped_column(Boolean, nullable=False)
