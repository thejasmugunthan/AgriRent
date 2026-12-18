from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, FetchedValue, ForeignKey, Integer, text
from sqlalchemy.dialects.mssql import BINARY, BIT, DATETIME2, NVARCHAR, TIMESTAMP, UNIQUEIDENTIFIER, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.billing import PaymentOrder, Refund
    from app.models.booking import Booking, BookingStatusHistory
    from app.models.communication import ConversationParticipant, Message, Notification
    from app.models.core import Address, AuditLog
    from app.models.engagement import Dispute, Review, SavedEquipment
    from app.models.market import Equipment, EquipmentAvailabilityBlock, OwnerDocument


class User(Base):
    """ORM mapping for [auth].[Users]."""

    __tablename__ = "Users"
    __table_args__ = {"schema": "auth"}

    user_id: Mapped[int] = mapped_column("UserId", BigInteger, primary_key=True, autoincrement=True)
    first_name: Mapped[str] = mapped_column("FirstName", NVARCHAR(100), nullable=False)
    last_name: Mapped[str] = mapped_column("LastName", NVARCHAR(100), nullable=False)
    email: Mapped[str] = mapped_column("Email", NVARCHAR(320), nullable=False)
    normalized_email: Mapped[str] = mapped_column("NormalizedEmail", NVARCHAR(320), nullable=False, unique=True)
    phone_number: Mapped[str | None] = mapped_column("PhoneNumber", NVARCHAR(16), nullable=True)
    password_hash: Mapped[str] = mapped_column("PasswordHash", NVARCHAR(512), nullable=False)
    is_email_verified: Mapped[bool] = mapped_column(
        "IsEmailVerified", BIT, nullable=False, default=False, server_default=text("0")
    )
    is_active: Mapped[bool] = mapped_column(
        "IsActive", BIT, nullable=False, default=True, server_default=text("1")
    )
    is_locked: Mapped[bool] = mapped_column(
        "IsLocked", BIT, nullable=False, default=False, server_default=text("0")
    )
    failed_login_attempts: Mapped[int] = mapped_column(
        "FailedLoginAttempts", Integer, nullable=False, default=0, server_default=text("0")
    )
    lockout_end: Mapped[datetime | None] = mapped_column("LockoutEnd", DATETIME2(precision=0), nullable=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(
        "PasswordChangedAt", DATETIME2(precision=0), nullable=True
    )
    last_login_at: Mapped[datetime | None] = mapped_column("LastLoginAt", DATETIME2(precision=0), nullable=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        "EmailVerifiedAt", DATETIME2(precision=0), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    user_roles: Mapped[list[UserRole]] = relationship(
        "UserRole",
        foreign_keys="UserRole.user_id",
        back_populates="user",
    )
    assigned_user_roles: Mapped[list[UserRole]] = relationship(
        "UserRole",
        foreign_keys="UserRole.assigned_by",
        back_populates="assigned_by_user",
    )
    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        "RefreshToken",
        back_populates="user",
    )
    addresses: Mapped[list[Address]] = relationship("Address", back_populates="user")
    audit_logs: Mapped[list[AuditLog]] = relationship("AuditLog", back_populates="user")
    owned_equipment: Mapped[list[Equipment]] = relationship("Equipment", back_populates="owner")
    availability_blocks_created: Mapped[list[EquipmentAvailabilityBlock]] = relationship(
        "EquipmentAvailabilityBlock",
        back_populates="created_by_user",
    )
    owner_documents: Mapped[list[OwnerDocument]] = relationship(
        "OwnerDocument",
        foreign_keys="OwnerDocument.owner_id",
        back_populates="owner",
    )
    verified_owner_documents: Mapped[list[OwnerDocument]] = relationship(
        "OwnerDocument",
        foreign_keys="OwnerDocument.verified_by",
        back_populates="verified_by_user",
    )
    bookings: Mapped[list[Booking]] = relationship("Booking", back_populates="renter")
    booking_status_changes: Mapped[list[BookingStatusHistory]] = relationship(
        "BookingStatusHistory",
        back_populates="changed_by_user",
    )
    payment_orders: Mapped[list[PaymentOrder]] = relationship("PaymentOrder", back_populates="user")
    created_refunds: Mapped[list[Refund]] = relationship("Refund", back_populates="created_by_user")
    conversation_participations: Mapped[list[ConversationParticipant]] = relationship(
        "ConversationParticipant",
        back_populates="user",
    )
    sent_messages: Mapped[list[Message]] = relationship("Message", back_populates="sender")
    notifications: Mapped[list[Notification]] = relationship("Notification", back_populates="user")
    reviews_given: Mapped[list[Review]] = relationship(
        "Review",
        foreign_keys="Review.reviewer_id",
        back_populates="reviewer",
    )
    reviews_received: Mapped[list[Review]] = relationship(
        "Review",
        foreign_keys="Review.reviewee_id",
        back_populates="reviewee",
    )
    saved_equipment: Mapped[list[SavedEquipment]] = relationship("SavedEquipment", back_populates="user")
    disputes_raised: Mapped[list[Dispute]] = relationship(
        "Dispute",
        foreign_keys="Dispute.raised_by",
        back_populates="raised_by_user",
    )
    disputes_assigned: Mapped[list[Dispute]] = relationship(
        "Dispute",
        foreign_keys="Dispute.assigned_to",
        back_populates="assigned_to_user",
    )
    disputes_resolved: Mapped[list[Dispute]] = relationship(
        "Dispute",
        foreign_keys="Dispute.resolved_by",
        back_populates="resolved_by_user",
    )


class Role(Base):
    """ORM mapping for [auth].[Roles]."""

    __tablename__ = "Roles"
    __table_args__ = {"schema": "auth"}

    role_id: Mapped[int] = mapped_column("RoleId", BigInteger, primary_key=True, autoincrement=True)
    role_name: Mapped[str] = mapped_column("RoleName", NVARCHAR(50), nullable=False)
    normalized_role_name: Mapped[str] = mapped_column(
        "NormalizedRoleName", NVARCHAR(50), nullable=False, unique=True
    )
    description: Mapped[str | None] = mapped_column("Description", NVARCHAR(250), nullable=True)
    is_system_role: Mapped[bool] = mapped_column(
        "IsSystemRole", BIT, nullable=False, default=False, server_default=text("0")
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

    user_roles: Mapped[list[UserRole]] = relationship("UserRole", back_populates="role")


class UserRole(Base):
    """ORM mapping for [auth].[UserRoles]."""

    __tablename__ = "UserRoles"
    __table_args__ = {"schema": "auth"}

    user_role_id: Mapped[int] = mapped_column("UserRoleId", BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    role_id: Mapped[int] = mapped_column(
        "RoleId",
        BigInteger,
        ForeignKey("auth.Roles.RoleId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        "AssignedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    assigned_by: Mapped[int | None] = mapped_column(
        "AssignedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )

    user: Mapped[User] = relationship("User", foreign_keys=[user_id], back_populates="user_roles")
    role: Mapped[Role] = relationship("Role", back_populates="user_roles")
    assigned_by_user: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[assigned_by],
        back_populates="assigned_user_roles",
    )


class RefreshToken(Base):
    """ORM mapping for [auth].[RefreshTokens]."""

    __tablename__ = "RefreshTokens"
    __table_args__ = {"schema": "auth"}

    refresh_token_id: Mapped[int] = mapped_column(
        "RefreshTokenId", BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    token_hash: Mapped[bytes] = mapped_column("TokenHash", BINARY(32), nullable=False, unique=True)
    token_family_id: Mapped[uuid.UUID] = mapped_column(
        "TokenFamilyId", UNIQUEIDENTIFIER(as_uuid=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    expires_at: Mapped[datetime] = mapped_column("ExpiresAt", DATETIME2(precision=0), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column("RevokedAt", DATETIME2(precision=0), nullable=True)
    replaced_by_token_id: Mapped[int | None] = mapped_column(
        "ReplacedByTokenId",
        BigInteger,
        ForeignKey("auth.RefreshTokens.RefreshTokenId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    revocation_reason: Mapped[str | None] = mapped_column("RevocationReason", NVARCHAR(250), nullable=True)
    created_by_ip: Mapped[str | None] = mapped_column("CreatedByIp", VARCHAR(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column("UserAgent", NVARCHAR(500), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    user: Mapped[User] = relationship("User", back_populates="refresh_tokens")
    replaced_by_token: Mapped[RefreshToken | None] = relationship(
        "RefreshToken",
        remote_side=[refresh_token_id],
        foreign_keys=[replaced_by_token_id],
    )
