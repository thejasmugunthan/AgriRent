from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, FetchedValue, ForeignKey, Integer, text
from sqlalchemy.dialects.mssql import BIT, CHAR, DATETIME2, DECIMAL, NVARCHAR, TIMESTAMP, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.booking import Booking


class PaymentOrder(Base):
    """ORM mapping for [billing].[PaymentOrders]."""

    __tablename__ = "PaymentOrders"
    __table_args__ = {"schema": "billing"}

    payment_order_id: Mapped[int] = mapped_column(
        "PaymentOrderId", BigInteger, primary_key=True, autoincrement=True
    )
    booking_id: Mapped[int] = mapped_column(
        "BookingId",
        BigInteger,
        ForeignKey("booking.Bookings.BookingId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        "UserId",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    order_number: Mapped[str] = mapped_column("OrderNumber", VARCHAR(60), nullable=False, unique=True)
    provider: Mapped[str] = mapped_column("Provider", VARCHAR(40), nullable=False)
    provider_order_id: Mapped[str | None] = mapped_column("ProviderOrderId", NVARCHAR(150), nullable=True)
    amount: Mapped[Decimal] = mapped_column("Amount", DECIMAL(18, 2, asdecimal=True), nullable=False)
    currency_code: Mapped[str] = mapped_column(
        "CurrencyCode", CHAR(3), nullable=False, default="INR", server_default=text("'INR'")
    )
    status: Mapped[str] = mapped_column(
        "Status", VARCHAR(30), nullable=False, default="CREATED", server_default=text("'CREATED'")
    )
    idempotency_key: Mapped[str] = mapped_column("IdempotencyKey", VARCHAR(100), nullable=False, unique=True)
    expires_at: Mapped[datetime | None] = mapped_column("ExpiresAt", DATETIME2(precision=0), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)
    row_version: Mapped[bytes] = mapped_column(
        "RowVersion", TIMESTAMP, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    booking: Mapped[Booking] = relationship("Booking", back_populates="payment_orders")
    user: Mapped[User] = relationship("User", back_populates="payment_orders")
    transactions: Mapped[list[PaymentTransaction]] = relationship(
        "PaymentTransaction",
        back_populates="payment_order",
    )


class PaymentTransaction(Base):
    """ORM mapping for [billing].[PaymentTransactions]."""

    __tablename__ = "PaymentTransactions"
    __table_args__ = {"schema": "billing"}

    payment_transaction_id: Mapped[int] = mapped_column(
        "PaymentTransactionId", BigInteger, primary_key=True, autoincrement=True
    )
    payment_order_id: Mapped[int] = mapped_column(
        "PaymentOrderId",
        BigInteger,
        ForeignKey("billing.PaymentOrders.PaymentOrderId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    provider_transaction_id: Mapped[str | None] = mapped_column(
        "ProviderTransactionId", NVARCHAR(150), nullable=True
    )
    transaction_type: Mapped[str] = mapped_column("TransactionType", VARCHAR(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column("Amount", DECIMAL(18, 2, asdecimal=True), nullable=False)
    currency_code: Mapped[str] = mapped_column(
        "CurrencyCode", CHAR(3), nullable=False, default="INR", server_default=text("'INR'")
    )
    status: Mapped[str] = mapped_column("Status", VARCHAR(30), nullable=False)
    payment_method: Mapped[str | None] = mapped_column("PaymentMethod", VARCHAR(30), nullable=True)
    failure_code: Mapped[str | None] = mapped_column("FailureCode", VARCHAR(100), nullable=True)
    failure_message: Mapped[str | None] = mapped_column("FailureMessage", NVARCHAR(500), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column("ProcessedAt", DATETIME2(precision=0), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    payment_order: Mapped[PaymentOrder] = relationship("PaymentOrder", back_populates="transactions")
    refunds: Mapped[list[Refund]] = relationship("Refund", back_populates="payment_transaction")


class Refund(Base):
    """ORM mapping for [billing].[Refunds]."""

    __tablename__ = "Refunds"
    __table_args__ = {"schema": "billing"}

    refund_id: Mapped[int] = mapped_column("RefundId", BigInteger, primary_key=True, autoincrement=True)
    payment_transaction_id: Mapped[int] = mapped_column(
        "PaymentTransactionId",
        BigInteger,
        ForeignKey("billing.PaymentTransactions.PaymentTransactionId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    refund_number: Mapped[str] = mapped_column("RefundNumber", VARCHAR(60), nullable=False, unique=True)
    provider_refund_id: Mapped[str | None] = mapped_column("ProviderRefundId", NVARCHAR(150), nullable=True)
    amount: Mapped[Decimal] = mapped_column("Amount", DECIMAL(18, 2, asdecimal=True), nullable=False)
    reason: Mapped[str | None] = mapped_column("Reason", NVARCHAR(500), nullable=True)
    status: Mapped[str] = mapped_column(
        "Status", VARCHAR(30), nullable=False, default="REQUESTED", server_default=text("'REQUESTED'")
    )
    requested_at: Mapped[datetime] = mapped_column(
        "RequestedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    processed_at: Mapped[datetime | None] = mapped_column("ProcessedAt", DATETIME2(precision=0), nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        "CreatedBy",
        BigInteger,
        ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
    )

    payment_transaction: Mapped[PaymentTransaction] = relationship(
        "PaymentTransaction",
        back_populates="refunds",
    )
    created_by_user: Mapped[User | None] = relationship("User", back_populates="created_refunds")


class PaymentWebhookEvent(Base):
    """ORM mapping for [billing].[PaymentWebhookEvents]."""

    __tablename__ = "PaymentWebhookEvents"
    __table_args__ = {"schema": "billing"}

    payment_webhook_event_id: Mapped[int] = mapped_column(
        "PaymentWebhookEventId", BigInteger, primary_key=True, autoincrement=True
    )
    provider: Mapped[str] = mapped_column("Provider", VARCHAR(40), nullable=False)
    provider_event_id: Mapped[str] = mapped_column("ProviderEventId", NVARCHAR(200), nullable=False)
    event_type: Mapped[str] = mapped_column("EventType", NVARCHAR(100), nullable=False)
    payload: Mapped[str] = mapped_column("Payload", NVARCHAR(None), nullable=False)
    signature_verified: Mapped[bool] = mapped_column(
        "SignatureVerified", BIT, nullable=False, default=False, server_default=text("0")
    )
    processing_status: Mapped[str] = mapped_column(
        "ProcessingStatus",
        VARCHAR(30),
        nullable=False,
        default="RECEIVED",
        server_default=text("'RECEIVED'"),
    )
    processing_attempts: Mapped[int] = mapped_column(
        "ProcessingAttempts", Integer, nullable=False, default=0, server_default=text("0")
    )
    received_at: Mapped[datetime] = mapped_column(
        "ReceivedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    processed_at: Mapped[datetime | None] = mapped_column("ProcessedAt", DATETIME2(precision=0), nullable=True)
    error_message: Mapped[str | None] = mapped_column("ErrorMessage", NVARCHAR(1000), nullable=True)
