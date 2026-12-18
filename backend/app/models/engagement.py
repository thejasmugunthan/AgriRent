from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, FetchedValue, ForeignKey, text
from sqlalchemy.dialects.mssql import BIT, DATETIME2, NVARCHAR, TIMESTAMP, TINYINT, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.booking import Booking
    from app.models.market import Equipment


class Review(Base):
    """ORM mapping for [engagement].[Reviews]."""

    __tablename__ = "Reviews"
    __table_args__ = {"schema": "engagement"}

    review_id: Mapped[int] = mapped_column("ReviewId", BigInteger, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(
        "BookingId",
        BigInteger,
        ForeignKey("booking.Bookings.BookingId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    reviewer_id: Mapped[int] = mapped_column(
        "ReviewerId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    reviewee_id: Mapped[int] = mapped_column(
        "RevieweeId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    equipment_id: Mapped[int] = mapped_column(
        "EquipmentId",
        BigInteger,
        ForeignKey("market.Equipment.EquipmentId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    rating: Mapped[int] = mapped_column("Rating", TINYINT, nullable=False)
    review_title: Mapped[str | None] = mapped_column("ReviewTitle", NVARCHAR(150), nullable=True)
    review_comment: Mapped[str | None] = mapped_column("ReviewComment", NVARCHAR(2000), nullable=True)
    is_verified: Mapped[bool] = mapped_column(
        "IsVerified", BIT, nullable=False, default=False, server_default=text("0")
    )
    is_visible: Mapped[bool] = mapped_column(
        "IsVisible", BIT, nullable=False, default=True, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)

    booking: Mapped[Booking] = relationship("Booking", back_populates="reviews")
    reviewer: Mapped[User] = relationship("User", foreign_keys=[reviewer_id], back_populates="reviews_given")
    reviewee: Mapped[User] = relationship(
        "User", foreign_keys=[reviewee_id], back_populates="reviews_received"
    )
    equipment: Mapped[Equipment] = relationship("Equipment", back_populates="reviews")


class SavedEquipment(Base):
    """ORM mapping for [engagement].[SavedEquipment]."""

    __tablename__ = "SavedEquipment"
    __table_args__ = {"schema": "engagement"}

    saved_equipment_id: Mapped[int] = mapped_column(
        "SavedEquipmentId", BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    equipment_id: Mapped[int] = mapped_column(
        "EquipmentId",
        BigInteger,
        ForeignKey("market.Equipment.EquipmentId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    saved_at: Mapped[datetime] = mapped_column(
        "SavedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    user: Mapped[User] = relationship("User", back_populates="saved_equipment")
    equipment: Mapped[Equipment] = relationship("Equipment", back_populates="saved_by_users")


class Dispute(Base):
    """ORM mapping for [engagement].[Disputes]."""

    __tablename__ = "Disputes"
    __table_args__ = {"schema": "engagement"}

    dispute_id: Mapped[int] = mapped_column("DisputeId", BigInteger, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(
        "BookingId",
        BigInteger,
        ForeignKey("booking.Bookings.BookingId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    raised_by: Mapped[int] = mapped_column(
        "RaisedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    assigned_to: Mapped[int | None] = mapped_column(
        "AssignedTo",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    dispute_number: Mapped[str] = mapped_column("DisputeNumber", VARCHAR(50), nullable=False, unique=True)
    dispute_type: Mapped[str] = mapped_column("DisputeType", VARCHAR(50), nullable=False)
    description: Mapped[str] = mapped_column("Description", NVARCHAR(2000), nullable=False)
    evidence_url: Mapped[str | None] = mapped_column("EvidenceUrl", NVARCHAR(1000), nullable=True)
    status: Mapped[str] = mapped_column(
        "Status", VARCHAR(30), nullable=False, default="OPEN", server_default=text("'OPEN'")
    )
    resolution: Mapped[str | None] = mapped_column("Resolution", NVARCHAR(2000), nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(
        "ResolvedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column("ResolvedAt", DATETIME2(precision=0), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    booking: Mapped[Booking] = relationship("Booking", back_populates="disputes")
    raised_by_user: Mapped[User] = relationship(
        "User", foreign_keys=[raised_by], back_populates="disputes_raised"
    )
    assigned_to_user: Mapped[User | None] = relationship(
        "User", foreign_keys=[assigned_to], back_populates="disputes_assigned"
    )
    resolved_by_user: Mapped[User | None] = relationship(
        "User", foreign_keys=[resolved_by], back_populates="disputes_resolved"
    )
