from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sys
import types

import pytest
from pydantic import ValidationError


def _ensure_pyodbc_stub() -> None:
    if "pyodbc" not in sys.modules:
        stub = types.ModuleType("pyodbc")
        stub.paramstyle = "qmark"  # type: ignore[attr-defined]
        stub.apilevel = "2.0"  # type: ignore[attr-defined]
        stub.threadsafety = 1  # type: ignore[attr-defined]
        stub.Error = Exception  # type: ignore[attr-defined]
        stub.Cursor = object  # type: ignore[attr-defined]
        stub.version = "5.0.0"  # type: ignore[attr-defined]
        sys.modules["pyodbc"] = stub


_ensure_pyodbc_stub()

from app.core.config import Settings  # noqa: E402
from app.engines.pricing import (  # noqa: E402
    calculate_rental_cost,
    derive_rental_days,
    derive_rental_hours,
    round2,
)
from app.schemas.bookings import BookingCreateRequest  # noqa: E402


def _zero_fee_settings(**overrides: object) -> types.SimpleNamespace:
    defaults: dict[str, object] = {
        "PRICING_SERVICE_FEE_BPS": 0,
        "PRICING_GST_BPS": 1800,
        "CURRENCY_CODE": "INR",
    }
    defaults.update(overrides)
    return types.SimpleNamespace(**defaults)


def test_hourly_pricing_calculation() -> None:
    breakdown = calculate_rental_cost(
        rental_type="hourly",
        hourly_rate=Decimal("450.00"),
        rental_hours=3,
        driver_included=True,
        security_deposit=Decimal("1000.00"),
        include_tax=False,
        settings=_zero_fee_settings(),
    )

    assert breakdown.rental_type == "hourly"
    assert breakdown.rental_hours == 3
    assert breakdown.rental_days == 0
    assert breakdown.hourly_rate == Decimal("450.00")
    assert breakdown.driver_included is True
    assert breakdown.base_rental_amount == Decimal("1350.00")
    assert breakdown.tax_rate_bps == 0
    assert breakdown.tax_amount == Decimal("0.00")
    assert breakdown.gst == Decimal("0.00")
    assert breakdown.security_deposit == Decimal("1000.00")
    assert breakdown.net_rental_cost == Decimal("1350.00")
    assert breakdown.total_payable == Decimal("2350.00")
    assert breakdown.estimated_total == Decimal("2350.00")
    assert breakdown.line_items[0].charge_type == "RENTAL"
    assert breakdown.line_items[0].quantity == 3


def test_daily_pricing_calculation() -> None:
    breakdown = calculate_rental_cost(
        rental_type="daily",
        rental_price_per_day=Decimal("1800.00"),
        rental_days=4,
        security_deposit=Decimal("3000.00"),
        include_tax=False,
        settings=_zero_fee_settings(),
    )

    assert breakdown.rental_type == "daily"
    assert breakdown.rental_days == 4
    assert breakdown.rental_hours is None
    assert breakdown.rental_price_per_day == Decimal("1800.00")
    assert breakdown.base_rental_amount == Decimal("7200.00")
    assert breakdown.net_rental_cost == Decimal("7200.00")
    assert breakdown.total_payable == Decimal("10200.00")


def test_charges_service_fee_gst_and_untaxed_deposit() -> None:
    settings = _zero_fee_settings(PRICING_SERVICE_FEE_BPS=500, PRICING_GST_BPS=1800)
    breakdown = calculate_rental_cost(
        rental_type="hourly",
        hourly_rate=Decimal("500.00"),
        rental_hours=2,
        transportation_charge=Decimal("250.00"),
        fuel_charge=Decimal("150.00"),
        additional_charges=Decimal("100.00"),
        security_deposit=Decimal("2000.00"),
        include_tax=True,
        settings=settings,
    )

    # base = 1000.00, charges = 500.00, service_fee (5% of base) = 50.00
    assert breakdown.base_rental_amount == Decimal("1000.00")
    assert breakdown.transportation_charge == Decimal("250.00")
    assert breakdown.fuel_charge == Decimal("150.00")
    assert breakdown.additional_charges == Decimal("100.00")
    assert breakdown.booking_charges_total == Decimal("500.00")
    assert breakdown.service_fee_amount == Decimal("50.00")
    assert breakdown.taxable_amount == Decimal("1550.00")

    # GST 18% of 1550.00 = 279.00; security deposit (2000.00) is NOT taxed
    assert breakdown.tax_rate_bps == 1800
    assert breakdown.tax_amount == Decimal("279.00")
    assert breakdown.gst == Decimal("279.00")
    assert breakdown.net_rental_cost == Decimal("1829.00")
    assert breakdown.total_payable == Decimal("3829.00")
    assert breakdown.estimated_total == Decimal("3829.00")

    deposit_items = [item for item in breakdown.line_items if item.charge_type == "SECURITY_DEPOSIT"]
    assert len(deposit_items) == 1
    assert deposit_items[0].is_refundable is True
    assert deposit_items[0].amount == Decimal("2000.00")


def test_decimal_round_half_up_precision() -> None:
    assert round2(Decimal("10.005")) == Decimal("10.01")
    assert round2(Decimal("10.004")) == Decimal("10.00")

    settings = _zero_fee_settings(PRICING_SERVICE_FEE_BPS=255, PRICING_GST_BPS=1800)
    breakdown = calculate_rental_cost(
        rental_type="hourly",
        hourly_rate=Decimal("333.335"),
        rental_hours=3,
        security_deposit=Decimal("500.005"),
        include_tax=True,
        settings=settings,
    )

    # unit_hourly = 333.34; base = 1000.02
    assert breakdown.hourly_rate == Decimal("333.34")
    assert breakdown.base_rental_amount == Decimal("1000.02")
    # service_fee = round2(1000.02 * 255 / 10000) = round2(25.50051) = 25.50
    assert breakdown.service_fee_amount == Decimal("25.50")
    assert breakdown.taxable_amount == Decimal("1025.52")
    # gst = round2(1025.52 * 1800 / 10000) = round2(184.5936) = 184.59
    assert breakdown.gst == Decimal("184.59")
    assert breakdown.security_deposit == Decimal("500.01")
    assert breakdown.total_payable == Decimal("1710.12")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rental_type": "hourly", "hourly_rate": Decimal("0.00"), "rental_hours": 2},
        {"rental_type": "hourly", "hourly_rate": Decimal("300.00"), "rental_hours": 0},
        {"rental_type": "daily", "rental_price_per_day": Decimal("0.00"), "rental_days": 1},
        {"rental_type": "daily", "rental_price_per_day": Decimal("1000.00"), "rental_days": 0},
        {"rental_type": "daily", "rental_price_per_day": Decimal("1000.00"), "rental_days": 1, "security_deposit": Decimal("-1")},
        {"rental_type": "daily", "rental_price_per_day": Decimal("1000.00"), "rental_days": 1, "transportation_charge": Decimal("-5")},
        {"rental_type": "weekly", "rental_price_per_day": Decimal("1000.00"), "rental_days": 1},
    ],
)
def test_invalid_pricing_inputs_raise_value_error(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        calculate_rental_cost(**kwargs)  # type: ignore[arg-type]


def test_derive_rental_hours_and_days() -> None:
    start = datetime(2027, 1, 10, 8, 0, 0)
    assert derive_rental_hours(start_at=start, end_at=start + timedelta(hours=3)) == 3
    assert derive_rental_hours(start_at=start, end_at=start + timedelta(hours=2, minutes=15)) == 3
    assert derive_rental_days(start_at=start, end_at=start + timedelta(days=2)) == 2
    assert derive_rental_days(start_at=start, end_at=start + timedelta(days=1, hours=4)) == 2

    with pytest.raises(ValueError):
        derive_rental_hours(start_at=start, end_at=start)
    with pytest.raises(ValueError):
        derive_rental_days(start_at=start, end_at=start - timedelta(hours=1))


def test_booking_create_request_schema_defaults_and_validation() -> None:
    start = datetime(2027, 3, 1, 9, 0, tzinfo=timezone.utc)
    end = datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc)

    req = BookingCreateRequest(
        equipmentId=10,
        rentalType="HOURLY",
        rentalHours=3,
        startAt=start,
        endAt=end,
    )
    assert req.rental_type == "hourly"
    assert req.rental_hours == 3
    assert req.include_tax is False

    with pytest.raises(ValidationError):
        BookingCreateRequest(
            equipmentId=10,
            rentalType="hourly",
            startAt=end,
            endAt=start,
        )
