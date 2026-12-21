from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, FetchedValue, ForeignKey, Integer, SmallInteger, text
from sqlalchemy.dialects.mssql import BIT, CHAR, DATETIME2, DECIMAL, NVARCHAR, TIMESTAMP, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.billing import PaymentOrder
    from app.models.communication import Conversation
    from app.models.core import Address
    from app.models.engagement import Dispute, Review
    from app.models.market import Equipment


class Booking(Base):
    """ORM mapping for [booking].[Bookings]."""

    __tablename__ = "Bookings"
    __table_args__ = {"schema": "booking"}

    booking_id: Mapped[int] = mapped_column("BookingId", BigInteger, primary_key=True, autoincrement=True)
    booking_number: Mapped[str] = mapped_column("BookingNumber", VARCHAR(40), nullable=False, unique=True)
    equipment_id: Mapped[int] = mapped_column(
        "EquipmentId",
        BigInteger,
        ForeignKey("market.Equipment.EquipmentId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    renter_id: Mapped[int] = mapped_column(
        "RenterId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    pickup_address_id: Mapped[int | None] = mapped_column(
        "PickupAddressId",
        BigInteger,
        ForeignKey("core.Addresses.AddressId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    delivery_address_id: Mapped[int | None] = mapped_column(
        "DeliveryAddressId",
        BigInteger,
        ForeignKey("core.Addresses.AddressId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    start_at: Mapped[datetime] = mapped_column("StartAt", DATETIME2(precision=0), nullable=False)
    end_at: Mapped[datetime] = mapped_column("EndAt", DATETIME2(precision=0), nullable=False)
    actual_return_at: Mapped[datetime | None] = mapped_column(
        "ActualReturnAt", DATETIME2(precision=0), nullable=True
    )
    rental_days: Mapped[int] = mapped_column("RentalDays", Integer, nullable=False)
    rental_type: Mapped[str] = mapped_column(
        "RentalType", VARCHAR(20), nullable=False, default="DAILY", server_default=text("'DAILY'")
    )
    rental_hours: Mapped[int | None] = mapped_column("RentalHours", SmallInteger, nullable=True)
    hourly_rate: Mapped[Decimal | None] = mapped_column(
        "HourlyRate", DECIMAL(18, 2, asdecimal=True), nullable=True
    )
    driver_included: Mapped[bool] = mapped_column(
        "DriverIncluded", BIT, nullable=False, default=False, server_default=text("0")
    )
    hold_expires_at: Mapped[datetime | None] = mapped_column(
        "HoldExpiresAt", DATETIME2(precision=0), nullable=True
    )
    rental_price_per_day: Mapped[Decimal] = mapped_column(
        "RentalPricePerDay", DECIMAL(18, 2, asdecimal=True), nullable=False
    )
    security_deposit: Mapped[Decimal] = mapped_column(
        "SecurityDeposit", DECIMAL(18, 2, asdecimal=True), nullable=False
    )
    sub_total: Mapped[Decimal] = mapped_column("SubTotal", DECIMAL(18, 2, asdecimal=True), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(
        "TotalAmount", DECIMAL(18, 2, asdecimal=True), nullable=False
    )
    currency_code: Mapped[str] = mapped_column(
        "CurrencyCode", CHAR(3), nullable=False, default="INR", server_default=text("'INR'")
    )
    status: Mapped[str] = mapped_column(
        "Status", VARCHAR(30), nullable=False, default="PENDING", server_default=text("'PENDING'")
    )
    renter_notes: Mapped[str | None] = mapped_column("RenterNotes", NVARCHAR(1000), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(
        "CancellationReason", NVARCHAR(500), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column("CancelledAt", DATETIME2(precision=0), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    equipment: Mapped[Equipment] = relationship("Equipment", back_populates="bookings")
    renter: Mapped[User] = relationship("User", back_populates="bookings")
    pickup_address: Mapped[Address | None] = relationship(
        "Address",
        foreign_keys=[pickup_address_id],
        back_populates="pickup_bookings",
    )
    delivery_address: Mapped[Address | None] = relationship(
        "Address",
        foreign_keys=[delivery_address_id],
        back_populates="delivery_bookings",
    )
    status_history: Mapped[list[BookingStatusHistory]] = relationship(
        "BookingStatusHistory",
        back_populates="booking",
    )
    charges: Mapped[list[BookingCharge]] = relationship("BookingCharge", back_populates="booking")
    payment_orders: Mapped[list[PaymentOrder]] = relationship("PaymentOrder", back_populates="booking")
    conversations: Mapped[list[Conversation]] = relationship("Conversation", back_populates="booking")
    reviews: Mapped[list[Review]] = relationship("Review", back_populates="booking")
    disputes: Mapped[list[Dispute]] = relationship("Dispute", back_populates="booking")


class BookingStatusHistory(Base):
    """ORM mapping for [booking].[BookingStatusHistory]."""

    __tablename__ = "BookingStatusHistory"
    __table_args__ = {"schema": "booking"}

    booking_status_history_id: Mapped[int] = mapped_column(
        "BookingStatusHistoryId", BigInteger, primary_key=True, autoincrement=True
    )
    booking_id: Mapped[int] = mapped_column(
        "BookingId",
        BigInteger,
        ForeignKey("booking.Bookings.BookingId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column("PreviousStatus", VARCHAR(30), nullable=True)
    new_status: Mapped[str] = mapped_column("NewStatus", VARCHAR(30), nullable=False)
    changed_by: Mapped[int | None] = mapped_column(
        "ChangedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    change_reason: Mapped[str | None] = mapped_column("ChangeReason", NVARCHAR(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        "ChangedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    booking: Mapped[Booking] = relationship("Booking", back_populates="status_history")
    changed_by_user: Mapped[User | None] = relationship("User", back_populates="booking_status_changes")


class BookingCharge(Base):
    """ORM mapping for [booking].[BookingCharges]."""

    __tablename__ = "BookingCharges"
    __table_args__ = {"schema": "booking"}

    booking_charge_id: Mapped[int] = mapped_column(
        "BookingChargeId", BigInteger, primary_key=True, autoincrement=True
    )
    booking_id: Mapped[int] = mapped_column(
        "BookingId",
        BigInteger,
        ForeignKey("booking.Bookings.BookingId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    charge_type: Mapped[str] = mapped_column("ChargeType", VARCHAR(40), nullable=False)
    description: Mapped[str | None] = mapped_column("Description", NVARCHAR(250), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(
        "Quantity",
        DECIMAL(10, 2, asdecimal=True),
        nullable=False,
        default=Decimal("1.00"),
        server_default=text("1"),
    )
    unit_price: Mapped[Decimal] = mapped_column("UnitPrice", DECIMAL(18, 2, asdecimal=True), nullable=False)
    amount: Mapped[Decimal] = mapped_column("Amount", DECIMAL(18, 2, asdecimal=True), nullable=False)
    is_refundable: Mapped[bool] = mapped_column(
        "IsRefundable", BIT, nullable=False, default=False, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    booking: Mapped[Booking] = relationship("Booking", back_populates="charges")
