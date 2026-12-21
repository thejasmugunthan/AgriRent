from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, FetchedValue, ForeignKey, SmallInteger, text
from sqlalchemy.dialects.mssql import BIT, DATETIME2, DECIMAL, NVARCHAR, TIMESTAMP, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.agri import OperationEquipmentCategory
    from app.models.auth import User
    from app.models.booking import Booking
    from app.models.core import Address
    from app.models.engagement import Review, SavedEquipment


class EquipmentCategory(Base):
    """ORM mapping for [market].[EquipmentCategories]."""

    __tablename__ = "EquipmentCategories"
    __table_args__ = {"schema": "market"}

    category_id: Mapped[int] = mapped_column("CategoryId", BigInteger, primary_key=True, autoincrement=True)
    parent_category_id: Mapped[int | None] = mapped_column(
        "ParentCategoryId",
        BigInteger,
        ForeignKey("market.EquipmentCategories.CategoryId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    category_name: Mapped[str] = mapped_column("CategoryName", NVARCHAR(100), nullable=False)
    category_slug: Mapped[str] = mapped_column("CategorySlug", VARCHAR(120), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column("Description", NVARCHAR(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        "IsActive", BIT, nullable=False, default=True, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    parent_category: Mapped[EquipmentCategory | None] = relationship(
        "EquipmentCategory",
        remote_side=[category_id],
        foreign_keys=[parent_category_id],
        back_populates="subcategories",
    )
    subcategories: Mapped[list[EquipmentCategory]] = relationship(
        "EquipmentCategory",
        foreign_keys=[parent_category_id],
        back_populates="parent_category",
    )
    equipment: Mapped[list[Equipment]] = relationship("Equipment", back_populates="category")
    operation_equipment_categories: Mapped[list[OperationEquipmentCategory]] = relationship(
        "OperationEquipmentCategory",
        back_populates="category",
    )


class Equipment(Base):
    """ORM mapping for [market].[Equipment]."""

    __tablename__ = "Equipment"
    __table_args__ = {"schema": "market"}

    equipment_id: Mapped[int] = mapped_column("EquipmentId", BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        "OwnerId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(
        "CategoryId",
        BigInteger,
        ForeignKey("market.EquipmentCategories.CategoryId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    address_id: Mapped[int] = mapped_column(
        "AddressId",
        BigInteger,
        ForeignKey("core.Addresses.AddressId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    equipment_name: Mapped[str] = mapped_column("EquipmentName", NVARCHAR(150), nullable=False)
    slug: Mapped[str] = mapped_column("Slug", VARCHAR(180), nullable=False, unique=True)
    description: Mapped[str] = mapped_column("Description", NVARCHAR(None), nullable=False)
    brand: Mapped[str | None] = mapped_column("Brand", NVARCHAR(100), nullable=True)
    model: Mapped[str | None] = mapped_column("Model", NVARCHAR(100), nullable=True)
    manufacturing_year: Mapped[int | None] = mapped_column("ManufacturingYear", SmallInteger, nullable=True)
    condition: Mapped[str] = mapped_column("Condition", VARCHAR(30), nullable=False)
    rental_price_per_day: Mapped[Decimal] = mapped_column(
        "RentalPricePerDay", DECIMAL(18, 2, asdecimal=True), nullable=False
    )
    security_deposit: Mapped[Decimal] = mapped_column(
        "SecurityDeposit",
        DECIMAL(18, 2, asdecimal=True),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0"),
    )
    minimum_rental_days: Mapped[int] = mapped_column(
        "MinimumRentalDays", SmallInteger, nullable=False, default=1, server_default=text("1")
    )
    maximum_rental_days: Mapped[int | None] = mapped_column("MaximumRentalDays", SmallInteger, nullable=True)
    rental_model: Mapped[str] = mapped_column(
        "RentalModel", VARCHAR(20), nullable=False, default="DAILY", server_default=text("'DAILY'")
    )
    rental_price_per_hour: Mapped[Decimal | None] = mapped_column(
        "RentalPricePerHour", DECIMAL(18, 2, asdecimal=True), nullable=True
    )
    minimum_rental_hours: Mapped[int] = mapped_column(
        "MinimumRentalHours", SmallInteger, nullable=False, default=1, server_default=text("1")
    )
    maximum_rental_hours: Mapped[int | None] = mapped_column("MaximumRentalHours", SmallInteger, nullable=True)
    driver_included: Mapped[bool] = mapped_column(
        "DriverIncluded", BIT, nullable=False, default=False, server_default=text("0")
    )
    fuel_included: Mapped[bool] = mapped_column(
        "FuelIncluded", BIT, nullable=False, default=False, server_default=text("0")
    )
    transportation_included: Mapped[bool] = mapped_column(
        "TransportationIncluded", BIT, nullable=False, default=False, server_default=text("0")
    )
    additional_hourly_charge: Mapped[Decimal] = mapped_column(
        "AdditionalHourlyCharge",
        DECIMAL(18, 2, asdecimal=True),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0"),
    )
    transportation_charge: Mapped[Decimal] = mapped_column(
        "TransportationCharge",
        DECIMAL(18, 2, asdecimal=True),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0"),
    )
    fuel_charge: Mapped[Decimal] = mapped_column(
        "FuelCharge",
        DECIMAL(18, 2, asdecimal=True),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0"),
    )
    service_area: Mapped[str | None] = mapped_column("ServiceArea", NVARCHAR(250), nullable=True)
    operating_hours_start: Mapped[str | None] = mapped_column("OperatingHoursStart", VARCHAR(5), nullable=True)
    operating_hours_end: Mapped[str | None] = mapped_column("OperatingHoursEnd", VARCHAR(5), nullable=True)
    available_weekdays: Mapped[str | None] = mapped_column("AvailableWeekdays", VARCHAR(50), nullable=True)
    booking_notice_hours: Mapped[int] = mapped_column(
        "BookingNoticeHours", SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    status: Mapped[str] = mapped_column(
        "Status", VARCHAR(30), nullable=False, default="DRAFT", server_default=text("'DRAFT'")
    )
    is_verified: Mapped[bool] = mapped_column(
        "IsVerified", BIT, nullable=False, default=False, server_default=text("0")
    )
    published_at: Mapped[datetime | None] = mapped_column("PublishedAt", DATETIME2(precision=0), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    owner: Mapped[User] = relationship("User", back_populates="owned_equipment")
    category: Mapped[EquipmentCategory] = relationship("EquipmentCategory", back_populates="equipment")
    address: Mapped[Address] = relationship("Address", back_populates="equipment")
    images: Mapped[list[EquipmentImage]] = relationship("EquipmentImage", back_populates="equipment")
    availability_blocks: Mapped[list[EquipmentAvailabilityBlock]] = relationship(
        "EquipmentAvailabilityBlock",
        back_populates="equipment",
    )
    bookings: Mapped[list[Booking]] = relationship("Booking", back_populates="equipment")
    reviews: Mapped[list[Review]] = relationship("Review", back_populates="equipment")
    saved_by_users: Mapped[list[SavedEquipment]] = relationship("SavedEquipment", back_populates="equipment")


class EquipmentImage(Base):
    """ORM mapping for [market].[EquipmentImages]."""

    __tablename__ = "EquipmentImages"
    __table_args__ = {"schema": "market"}

    equipment_image_id: Mapped[int] = mapped_column(
        "EquipmentImageId", BigInteger, primary_key=True, autoincrement=True
    )
    equipment_id: Mapped[int] = mapped_column(
        "EquipmentId",
        BigInteger,
        ForeignKey("market.Equipment.EquipmentId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    image_url: Mapped[str] = mapped_column("ImageUrl", NVARCHAR(1000), nullable=False)
    storage_key: Mapped[str] = mapped_column("StorageKey", NVARCHAR(500), nullable=False, unique=True)
    alt_text: Mapped[str | None] = mapped_column("AltText", NVARCHAR(250), nullable=True)
    display_order: Mapped[int] = mapped_column(
        "DisplayOrder", SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    is_primary: Mapped[bool] = mapped_column(
        "IsPrimary", BIT, nullable=False, default=False, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    equipment: Mapped[Equipment] = relationship("Equipment", back_populates="images")


class EquipmentAvailabilityBlock(Base):
    """ORM mapping for [market].[EquipmentAvailabilityBlocks]."""

    __tablename__ = "EquipmentAvailabilityBlocks"
    __table_args__ = {"schema": "market"}

    availability_block_id: Mapped[int] = mapped_column(
        "AvailabilityBlockId", BigInteger, primary_key=True, autoincrement=True
    )
    equipment_id: Mapped[int] = mapped_column(
        "EquipmentId",
        BigInteger,
        ForeignKey("market.Equipment.EquipmentId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    start_at: Mapped[datetime] = mapped_column("StartAt", DATETIME2(precision=0), nullable=False)
    end_at: Mapped[datetime] = mapped_column("EndAt", DATETIME2(precision=0), nullable=False)
    block_type: Mapped[str] = mapped_column("BlockType", VARCHAR(30), nullable=False)
    reason: Mapped[str | None] = mapped_column("Reason", NVARCHAR(250), nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        "CreatedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    equipment: Mapped[Equipment] = relationship("Equipment", back_populates="availability_blocks")
    created_by_user: Mapped[User | None] = relationship(
        "User",
        back_populates="availability_blocks_created",
    )


class OwnerDocument(Base):
    """ORM mapping for [market].[OwnerDocuments]."""

    __tablename__ = "OwnerDocuments"
    __table_args__ = {"schema": "market"}

    owner_document_id: Mapped[int] = mapped_column(
        "OwnerDocumentId", BigInteger, primary_key=True, autoincrement=True
    )
    owner_id: Mapped[int] = mapped_column(
        "OwnerId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column("DocumentType", VARCHAR(50), nullable=False)
    document_number: Mapped[str | None] = mapped_column("DocumentNumber", NVARCHAR(100), nullable=True)
    document_url: Mapped[str] = mapped_column("DocumentUrl", NVARCHAR(1000), nullable=False)
    storage_key: Mapped[str] = mapped_column("StorageKey", NVARCHAR(500), nullable=False, unique=True)
    verification_status: Mapped[str] = mapped_column(
        "VerificationStatus", VARCHAR(30), nullable=False, default="PENDING", server_default=text("'PENDING'")
    )
    verified_by: Mapped[int | None] = mapped_column(
        "VerifiedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column("VerifiedAt", DATETIME2(precision=0), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column("RejectionReason", NVARCHAR(500), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        "UploadedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    owner: Mapped[User] = relationship("User", foreign_keys=[owner_id], back_populates="owner_documents")
    verified_by_user: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[verified_by],
        back_populates="verified_owner_documents",
    )
