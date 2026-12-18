from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, text
from sqlalchemy.dialects.mssql import BIT, DATETIME2, NVARCHAR, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.booking import Booking


class Conversation(Base):
    """ORM mapping for [communication].[Conversations]."""

    __tablename__ = "Conversations"
    __table_args__ = {"schema": "communication"}

    conversation_id: Mapped[int] = mapped_column(
        "ConversationId", BigInteger, primary_key=True, autoincrement=True
    )
    conversation_type: Mapped[str] = mapped_column("ConversationType", VARCHAR(30), nullable=False)
    booking_id: Mapped[int | None] = mapped_column(
        "BookingId",
        BigInteger,
        ForeignKey("booking.Bookings.BookingId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )
    subject: Mapped[str | None] = mapped_column("Subject", NVARCHAR(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        "IsActive", BIT, nullable=False, default=True, server_default=text("1")
    )

    booking: Mapped[Booking | None] = relationship("Booking", back_populates="conversations")
    participants: Mapped[list[ConversationParticipant]] = relationship(
        "ConversationParticipant",
        back_populates="conversation",
    )
    messages: Mapped[list[Message]] = relationship("Message", back_populates="conversation")


class ConversationParticipant(Base):
    """ORM mapping for [communication].[ConversationParticipants]."""

    __tablename__ = "ConversationParticipants"
    __table_args__ = {"schema": "communication"}

    conversation_participant_id: Mapped[int] = mapped_column(
        "ConversationParticipantId", BigInteger, primary_key=True, autoincrement=True
    )
    conversation_id: Mapped[int] = mapped_column(
        "ConversationId",
        BigInteger,
        ForeignKey("communication.Conversations.ConversationId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    joined_at: Mapped[datetime] = mapped_column(
        "JoinedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    left_at: Mapped[datetime | None] = mapped_column("LeftAt", DATETIME2(precision=0), nullable=True)
    last_read_at: Mapped[datetime | None] = mapped_column("LastReadAt", DATETIME2(precision=0), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        "IsActive", BIT, nullable=False, default=True, server_default=text("1")
    )

    conversation: Mapped[Conversation] = relationship("Conversation", back_populates="participants")
    user: Mapped[User] = relationship("User", back_populates="conversation_participations")


class Message(Base):
    """ORM mapping for [communication].[Messages]."""

    __tablename__ = "Messages"
    __table_args__ = {"schema": "communication"}

    message_id: Mapped[int] = mapped_column("MessageId", BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        "ConversationId",
        BigInteger,
        ForeignKey("communication.Conversations.ConversationId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    sender_id: Mapped[int] = mapped_column(
        "SenderId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    message_type: Mapped[str] = mapped_column(
        "MessageType", VARCHAR(30), nullable=False, default="TEXT", server_default=text("'TEXT'")
    )
    message_content: Mapped[str | None] = mapped_column("MessageContent", NVARCHAR(None), nullable=True)
    attachment_url: Mapped[str | None] = mapped_column("AttachmentUrl", NVARCHAR(1000), nullable=True)
    sent_at: Mapped[datetime] = mapped_column(
        "SentAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    edited_at: Mapped[datetime | None] = mapped_column("EditedAt", DATETIME2(precision=0), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column("DeletedAt", DATETIME2(precision=0), nullable=True)

    conversation: Mapped[Conversation] = relationship("Conversation", back_populates="messages")
    sender: Mapped[User] = relationship("User", back_populates="sent_messages")


class Notification(Base):
    """ORM mapping for [communication].[Notifications]."""

    __tablename__ = "Notifications"
    __table_args__ = {"schema": "communication"}

    notification_id: Mapped[int] = mapped_column(
        "NotificationId", BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    notification_type: Mapped[str] = mapped_column("NotificationType", VARCHAR(50), nullable=False)
    title: Mapped[str] = mapped_column("Title", NVARCHAR(200), nullable=False)
    message: Mapped[str] = mapped_column("Message", NVARCHAR(1000), nullable=False)
    reference_type: Mapped[str | None] = mapped_column("ReferenceType", VARCHAR(50), nullable=True)
    reference_id: Mapped[int | None] = mapped_column("ReferenceId", BigInteger, nullable=True)
    is_read: Mapped[bool] = mapped_column(
        "IsRead", BIT, nullable=False, default=False, server_default=text("0")
    )
    read_at: Mapped[datetime | None] = mapped_column("ReadAt", DATETIME2(precision=0), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    user: Mapped[User] = relationship("User", back_populates="notifications")
