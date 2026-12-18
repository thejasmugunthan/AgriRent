from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, FetchedValue, ForeignKey, text
from sqlalchemy.dialects.mssql import BIT, DATETIME2, DECIMAL, NVARCHAR, TIMESTAMP, UNIQUEIDENTIFIER, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.booking import Booking
    from app.models.market import Equipment


class State(Base):
    """ORM mapping for [core].[States]."""

    __tablename__ = "States"
    __table_args__ = {"schema": "core"}

    state_id: Mapped[int] = mapped_column("StateId", BigInteger, primary_key=True, autoincrement=True)
    state_code: Mapped[str] = mapped_column("StateCode", VARCHAR(10), nullable=False, unique=True)
    state_name: Mapped[str] = mapped_column("StateName", NVARCHAR(100), nullable=False, unique=True)
    state_type: Mapped[str] = mapped_column(
        "StateType", VARCHAR(20), nullable=False, default="STATE", server_default=text("'STATE'")
    )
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

    districts: Mapped[list[District]] = relationship("District", back_populates="state")


class District(Base):
    """ORM mapping for [core].[Districts]."""

    __tablename__ = "Districts"
    __table_args__ = {"schema": "core"}

    district_id: Mapped[int] = mapped_column("DistrictId", BigInteger, primary_key=True, autoincrement=True)
    state_id: Mapped[int] = mapped_column(
        "StateId",
        BigInteger,
        ForeignKey("core.States.StateId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    district_code: Mapped[str | None] = mapped_column("DistrictCode", VARCHAR(20), nullable=True)
    district_name: Mapped[str] = mapped_column("DistrictName", NVARCHAR(100), nullable=False)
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

    state: Mapped[State] = relationship("State", back_populates="districts")
    addresses: Mapped[list[Address]] = relationship("Address", back_populates="district")


class Address(Base):
    """ORM mapping for [core].[Addresses]."""

    __tablename__ = "Addresses"
    __table_args__ = {"schema": "core"}

    address_id: Mapped[int] = mapped_column("AddressId", BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    address_type: Mapped[str] = mapped_column("AddressType", VARCHAR(30), nullable=False)
    address_line1: Mapped[str] = mapped_column("AddressLine1", NVARCHAR(200), nullable=False)
    address_line2: Mapped[str | None] = mapped_column("AddressLine2", NVARCHAR(200), nullable=True)
    village: Mapped[str | None] = mapped_column("Village", NVARCHAR(100), nullable=True)
    locality: Mapped[str | None] = mapped_column("Locality", NVARCHAR(100), nullable=True)
    district_id: Mapped[int] = mapped_column(
        "DistrictId",
        BigInteger,
        ForeignKey("core.Districts.DistrictId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    postal_code: Mapped[str] = mapped_column("PostalCode", VARCHAR(10), nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column("Latitude", DECIMAL(9, 6, asdecimal=True), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column("Longitude", DECIMAL(9, 6, asdecimal=True), nullable=True)
    is_default: Mapped[bool] = mapped_column(
        "IsDefault", BIT, nullable=False, default=False, server_default=text("0")
    )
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

    user: Mapped[User] = relationship("User", back_populates="addresses")
    district: Mapped[District] = relationship("District", back_populates="addresses")
    equipment: Mapped[list[Equipment]] = relationship("Equipment", back_populates="address")
    pickup_bookings: Mapped[list[Booking]] = relationship(
        "Booking",
        foreign_keys="Booking.pickup_address_id",
        back_populates="pickup_address",
    )
    delivery_bookings: Mapped[list[Booking]] = relationship(
        "Booking",
        foreign_keys="Booking.delivery_address_id",
        back_populates="delivery_address",
    )


class AuditLog(Base):
    """ORM mapping for [core].[AuditLogs]."""

    __tablename__ = "AuditLogs"
    __table_args__ = {"schema": "core"}

    audit_log_id: Mapped[int] = mapped_column("AuditLogId", BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    schema_name: Mapped[str] = mapped_column("SchemaName", VARCHAR(50), nullable=False)
    table_name: Mapped[str] = mapped_column("TableName", VARCHAR(100), nullable=False)
    record_id: Mapped[str] = mapped_column("RecordId", NVARCHAR(100), nullable=False)
    action_type: Mapped[str] = mapped_column("ActionType", VARCHAR(20), nullable=False)
    old_values: Mapped[str | None] = mapped_column("OldValues", NVARCHAR(None), nullable=True)
    new_values: Mapped[str | None] = mapped_column("NewValues", NVARCHAR(None), nullable=True)
    ip_address: Mapped[str | None] = mapped_column("IpAddress", VARCHAR(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column("UserAgent", NVARCHAR(500), nullable=True)
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(
        "CorrelationId", UNIQUEIDENTIFIER(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=3), nullable=False, server_default=text("sysutcdatetime()")
    )

    user: Mapped[User | None] = relationship("User", back_populates="audit_logs")
