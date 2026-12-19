from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Literal

from pydantic import Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.engines.tables import Equipment
from app.schemas.intelligence_common import CamelModel, StrictCamelModel

TWO_PLACES = Decimal("0.01")
DEFAULT_CURRENCY_CODE = "INR"
DEFAULT_SERVICE_FEE_BPS = 0
DEFAULT_GST_BPS = 1800


# Round a Decimal monetary amount to two decimal places using HALF_UP.
def round2(value: Decimal) -> Decimal:
    """Round a Decimal to 2 decimal places using standard financial HALF_UP."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class BookingChargeInput(StrictCamelModel):
    """Explicit optional charge or discount line item."""

    charge_type: Literal["DELIVERY", "PICKUP", "SERVICE_FEE", "DISCOUNT", "OTHER"]
    description: str = Field(..., min_length=1, max_length=200)
    amount: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("1000000.00"))


class PricingEstimateRequest(StrictCamelModel):
    """Input for deterministic rental cost estimation.

    Either supply `equipment_id` (to read authoritative owner-listed rates from
    `market.Equipment`) or supply explicit owner-listed `rental_price_per_day`
    and `security_deposit` directly. Owner rates are never fabricated or overridden.
    """

    equipment_id: int | None = Field(default=None, ge=1)
    rental_price_per_day: Decimal | None = Field(default=None, gt=Decimal("0.00"))
    security_deposit: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    rental_days: int | None = Field(default=None, ge=1, le=365)
    start_at: datetime | None = None
    end_at: datetime | None = None
    booking_charges: list[BookingChargeInput] = Field(default_factory=list)
    include_tax: bool = True

    @model_validator(mode="after")
    # Validate pricing request fields so rate source and rental duration are present.
    def validate_inputs(self) -> PricingEstimateRequest:
        if self.equipment_id is None and self.rental_price_per_day is None:
            raise ValueError(
                "Either equipmentId or owner-listed rentalPricePerDay must be provided."
            )
        if self.start_at is not None or self.end_at is not None:
            if self.start_at is None or self.end_at is None:
                raise ValueError("Both startAt and endAt are required when specifying dates.")
            if self.end_at <= self.start_at:
                raise ValueError("endAt must be strictly after startAt.")
        elif self.rental_days is None:
            raise ValueError("Either rentalDays or startAt/endAt must be provided.")
        return self


class PricingLineItem(CamelModel):
    charge_type: str
    description: str
    quantity: int
    unit_price: Decimal
    amount: Decimal
    is_refundable: bool


class PricingBreakdown(CamelModel):
    currency_code: str
    rental_days: int
    rental_price_per_day: Decimal
    base_rental_amount: Decimal
    security_deposit: Decimal
    booking_charges_total: Decimal
    service_fee_amount: Decimal
    discount_total: Decimal
    taxable_amount: Decimal
    tax_rate_bps: int
    tax_amount: Decimal
    net_rental_cost: Decimal
    total_payable: Decimal
    line_items: list[PricingLineItem]
    price_source: Literal["DATABASE_LISTING", "OWNER_LISTED_INPUT"]
    notes: list[str] = Field(default_factory=list)


# Derive whole rental days from explicit count or start/end timestamps.
def derive_rental_days(
    rental_days: int | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> int:
    """Derive whole rental days deterministically from duration or UTC timestamps."""
    if start_at is not None and end_at is not None:
        if end_at <= start_at:
            raise ValueError("endAt must be strictly after startAt.")
        seconds = (end_at - start_at).total_seconds()
        return max(1, math.ceil(seconds / 86400.0))
    if rental_days is not None and rental_days >= 1:
        return rental_days
    raise ValueError("Either rentalDays >= 1 or valid startAt/endAt must be supplied.")


# Calculate deterministic rental pricing line items, taxes, and totals.
def calculate_rental_cost(
    *,
    rental_price_per_day: Decimal,
    rental_days: int,
    security_deposit: Decimal = Decimal("0.00"),
    booking_charges: list[BookingChargeInput] | None = None,
    include_tax: bool = True,
    price_source: Literal["DATABASE_LISTING", "OWNER_LISTED_INPUT"] = "OWNER_LISTED_INPUT",
    settings: Settings | None = None,
) -> PricingBreakdown:
    """Compute an exact, deterministic rental cost breakdown without fabricated multipliers."""
    if rental_price_per_day <= 0:
        raise ValueError("rental_price_per_day must be greater than 0.")
    if rental_days < 1:
        raise ValueError("rental_days must be at least 1.")
    if security_deposit < 0:
        raise ValueError("security_deposit cannot be negative.")

    cfg = settings or get_settings()
    currency_code = getattr(cfg, "CURRENCY_CODE", DEFAULT_CURRENCY_CODE)
    service_fee_bps = int(getattr(cfg, "PRICING_SERVICE_FEE_BPS", DEFAULT_SERVICE_FEE_BPS))
    gst_bps = int(getattr(cfg, "PRICING_GST_BPS", DEFAULT_GST_BPS))

    unit_rate = round2(Decimal(rental_price_per_day))
    deposit = round2(Decimal(security_deposit))
    base_rental = round2(unit_rate * Decimal(rental_days))

    line_items: list[PricingLineItem] = [
        PricingLineItem(
            charge_type="RENTAL",
            description=f"Base rental ({rental_days} day(s) @ {unit_rate}/day)",
            quantity=rental_days,
            unit_price=unit_rate,
            amount=base_rental,
            is_refundable=False,
        )
    ]

    charges_total = Decimal("0.00")
    discount_total = Decimal("0.00")
    has_explicit_service_fee = False

    for charge in booking_charges or []:
        amt = round2(charge.amount)
        if charge.charge_type == "DISCOUNT":
            discount_total = round2(discount_total + amt)
            line_items.append(
                PricingLineItem(
                    charge_type="DISCOUNT",
                    description=charge.description,
                    quantity=1,
                    unit_price=amt,
                    amount=amt,
                    is_refundable=False,
                )
            )
        else:
            if charge.charge_type == "SERVICE_FEE":
                has_explicit_service_fee = True
            charges_total = round2(charges_total + amt)
            line_items.append(
                PricingLineItem(
                    charge_type=charge.charge_type,
                    description=charge.description,
                    quantity=1,
                    unit_price=amt,
                    amount=amt,
                    is_refundable=False,
                )
            )

    configured_service_fee = Decimal("0.00")
    if not has_explicit_service_fee and service_fee_bps > 0:
        configured_service_fee = round2(
            base_rental * Decimal(service_fee_bps) / Decimal(10000)
        )
        if configured_service_fee > 0:
            line_items.append(
                PricingLineItem(
                    charge_type="SERVICE_FEE",
                    description=f"Platform service fee ({service_fee_bps} bps)",
                    quantity=1,
                    unit_price=configured_service_fee,
                    amount=configured_service_fee,
                    is_refundable=False,
                )
            )

    pre_discount_subtotal = round2(base_rental + charges_total + configured_service_fee)
    # Clamp discount so taxable rental subtotal never drops below 0.00
    applied_discount = min(discount_total, pre_discount_subtotal)
    taxable_amount = round2(pre_discount_subtotal - applied_discount)

    tax_rate_bps = gst_bps if include_tax else 0
    tax_amount = (
        round2(taxable_amount * Decimal(tax_rate_bps) / Decimal(10000))
        if tax_rate_bps > 0
        else Decimal("0.00")
    )
    if tax_amount > 0:
        line_items.append(
            PricingLineItem(
                charge_type="TAX",
                description=f"Configured GST ({Decimal(tax_rate_bps) / Decimal(100)}%)",
                quantity=1,
                unit_price=tax_amount,
                amount=tax_amount,
                is_refundable=False,
            )
        )

    if deposit > 0:
        line_items.append(
            PricingLineItem(
                charge_type="SECURITY_DEPOSIT",
                description="Refundable security deposit",
                quantity=1,
                unit_price=deposit,
                amount=deposit,
                is_refundable=True,
            )
        )

    net_rental_cost = round2(taxable_amount + tax_amount)
    total_payable = round2(net_rental_cost + deposit)

    notes = [
        "Calculated deterministically from owner-listed daily rate and configured tax policy.",
        "No ML surge multipliers or hidden rate overrides are applied.",
    ]
    if applied_discount < discount_total:
        notes.append("Discount was capped at the pre-tax rental subtotal to prevent negative totals.")

    return PricingBreakdown(
        currency_code=currency_code,
        rental_days=rental_days,
        rental_price_per_day=unit_rate,
        base_rental_amount=base_rental,
        security_deposit=deposit,
        booking_charges_total=charges_total,
        service_fee_amount=configured_service_fee,
        discount_total=applied_discount,
        taxable_amount=taxable_amount,
        tax_rate_bps=tax_rate_bps,
        tax_amount=tax_amount,
        net_rental_cost=net_rental_cost,
        total_payable=total_payable,
        line_items=line_items,
        price_source=price_source,
        notes=notes,
    )


# Estimate equipment rental pricing from DB listing rates or owner-supplied inputs.
def estimate_equipment_pricing(
    db: Session | None,
    req: PricingEstimateRequest,
    settings: Settings | None = None,
) -> PricingBreakdown:
    """Estimate rental breakdown using DB equipment record if equipment_id is given."""
    rental_days = derive_rental_days(
        rental_days=req.rental_days,
        start_at=req.start_at,
        end_at=req.end_at,
    )

    if req.equipment_id is not None:
        if db is None:
            raise AppException(
                code="DATABASE_UNAVAILABLE",
                message="Database session is required when estimating by equipmentId.",
                status_code=503,
            )
        equip = db.execute(
            select(Equipment).where(Equipment.EquipmentId == req.equipment_id)
        ).scalar_one_or_none()
        if equip is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {req.equipment_id} was not found.",
                status_code=404,
            )
        if rental_days < equip.MinimumRentalDays:
            raise AppException(
                code="DURATION_BELOW_MINIMUM",
                message=(
                    f"Requested {rental_days} day(s) is below the minimum rental period "
                    f"of {equip.MinimumRentalDays} day(s)."
                ),
                status_code=422,
            )
        if equip.MaximumRentalDays is not None and rental_days > equip.MaximumRentalDays:
            raise AppException(
                code="DURATION_ABOVE_MAXIMUM",
                message=(
                    f"Requested {rental_days} day(s) exceeds the maximum rental period "
                    f"of {equip.MaximumRentalDays} day(s)."
                ),
                status_code=422,
            )
        return calculate_rental_cost(
            rental_price_per_day=equip.RentalPricePerDay,
            rental_days=rental_days,
            security_deposit=equip.SecurityDeposit,
            booking_charges=req.booking_charges,
            include_tax=req.include_tax,
            price_source="DATABASE_LISTING",
            settings=settings,
        )

    assert req.rental_price_per_day is not None
    return calculate_rental_cost(
        rental_price_per_day=req.rental_price_per_day,
        rental_days=rental_days,
        security_deposit=req.security_deposit,
        booking_charges=req.booking_charges,
        include_tax=req.include_tax,
        price_source="OWNER_LISTED_INPUT",
        settings=settings,
    )
