from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import sys
import types

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session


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

from app.core.exceptions import AppException  # noqa: E402
from app.models.booking import Booking  # noqa: E402
from app.models.market import Equipment, EquipmentAvailabilityBlock  # noqa: E402
from app.schemas.bookings import BookingCreateRequest  # noqa: E402
from app.services.booking_service import BookingService  # noqa: E402


SCHEMA_TRANSLATE_MAP = {
    "auth": None,
    "core": None,
    "market": None,
    "booking": None,
    "agri": None,
    "billing": None,
    "comm": None,
    "engage": None,
}


def _create_sqlite_schema(conn) -> None:
    ddl_statements = [
        """
        CREATE TABLE Users (
            UserId INTEGER PRIMARY KEY AUTOINCREMENT,
            FirstName TEXT NOT NULL,
            LastName TEXT NOT NULL,
            Email TEXT NOT NULL UNIQUE,
            NormalizedEmail TEXT,
            PhoneNumber TEXT,
            PasswordHash TEXT NOT NULL,
            IsEmailVerified INTEGER NOT NULL DEFAULT 1,
            IsActive INTEGER NOT NULL DEFAULT 1,
            IsLocked INTEGER NOT NULL DEFAULT 0,
            FailedLoginAttempts INTEGER NOT NULL DEFAULT 0,
            LockoutEnd DATETIME,
            PasswordChangedAt DATETIME,
            LastLoginAt DATETIME,
            EmailVerifiedAt DATETIME,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE States (
            StateId INTEGER PRIMARY KEY AUTOINCREMENT,
            StateCode TEXT NOT NULL,
            StateName TEXT NOT NULL,
            StateType TEXT NOT NULL DEFAULT 'STATE',
            IsActive INTEGER NOT NULL DEFAULT 1,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE Districts (
            DistrictId INTEGER PRIMARY KEY AUTOINCREMENT,
            StateId INTEGER NOT NULL,
            DistrictCode TEXT,
            DistrictName TEXT NOT NULL,
            IsActive INTEGER NOT NULL DEFAULT 1,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE Addresses (
            AddressId INTEGER PRIMARY KEY AUTOINCREMENT,
            UserId INTEGER,
            AddressType TEXT NOT NULL DEFAULT 'FARM',
            AddressLine1 TEXT NOT NULL,
            AddressLine2 TEXT,
            Village TEXT,
            Locality TEXT,
            DistrictId INTEGER NOT NULL,
            PostalCode TEXT NOT NULL,
            Latitude NUMERIC,
            Longitude NUMERIC,
            IsDefault INTEGER NOT NULL DEFAULT 0,
            IsActive INTEGER NOT NULL DEFAULT 1,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE EquipmentCategories (
            CategoryId INTEGER PRIMARY KEY AUTOINCREMENT,
            ParentCategoryId INTEGER,
            CategoryName TEXT NOT NULL,
            CategorySlug TEXT NOT NULL UNIQUE,
            Description TEXT,
            IsActive INTEGER NOT NULL DEFAULT 1,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE Equipment (
            EquipmentId INTEGER PRIMARY KEY AUTOINCREMENT,
            OwnerId INTEGER NOT NULL,
            CategoryId INTEGER NOT NULL,
            AddressId INTEGER NOT NULL,
            EquipmentName TEXT NOT NULL,
            Slug TEXT NOT NULL UNIQUE,
            Description TEXT NOT NULL,
            Brand TEXT,
            Model TEXT,
            ManufacturingYear INTEGER,
            Condition TEXT NOT NULL,
            RentalPricePerDay NUMERIC NOT NULL,
            SecurityDeposit NUMERIC NOT NULL DEFAULT 0,
            MinimumRentalDays INTEGER NOT NULL DEFAULT 1,
            MaximumRentalDays INTEGER,
            RentalModel TEXT NOT NULL DEFAULT 'DAILY',
            RentalPricePerHour NUMERIC,
            MinimumRentalHours INTEGER NOT NULL DEFAULT 1,
            MaximumRentalHours INTEGER,
            DriverIncluded INTEGER NOT NULL DEFAULT 0,
            FuelIncluded INTEGER NOT NULL DEFAULT 0,
            TransportationIncluded INTEGER NOT NULL DEFAULT 0,
            AdditionalHourlyCharge NUMERIC NOT NULL DEFAULT 0,
            TransportationCharge NUMERIC NOT NULL DEFAULT 0,
            FuelCharge NUMERIC NOT NULL DEFAULT 0,
            ServiceArea TEXT,
            OperatingHoursStart TEXT,
            OperatingHoursEnd TEXT,
            AvailableWeekdays TEXT,
            BookingNoticeHours INTEGER NOT NULL DEFAULT 0,
            Status TEXT NOT NULL DEFAULT 'PUBLISHED',
            IsVerified INTEGER NOT NULL DEFAULT 1,
            PublishedAt DATETIME,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE EquipmentImages (
            EquipmentImageId INTEGER PRIMARY KEY AUTOINCREMENT,
            EquipmentId INTEGER NOT NULL,
            ImageUrl TEXT NOT NULL,
            StorageKey TEXT NOT NULL UNIQUE,
            AltText TEXT,
            DisplayOrder INTEGER NOT NULL DEFAULT 0,
            IsPrimary INTEGER NOT NULL DEFAULT 0,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE EquipmentAvailabilityBlocks (
            AvailabilityBlockId INTEGER PRIMARY KEY AUTOINCREMENT,
            EquipmentId INTEGER NOT NULL,
            StartAt DATETIME NOT NULL,
            EndAt DATETIME NOT NULL,
            BlockType TEXT NOT NULL,
            Reason TEXT,
            CreatedBy INTEGER,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE Bookings (
            BookingId INTEGER PRIMARY KEY AUTOINCREMENT,
            BookingNumber TEXT NOT NULL UNIQUE,
            EquipmentId INTEGER NOT NULL,
            RenterId INTEGER NOT NULL,
            PickupAddressId INTEGER,
            DeliveryAddressId INTEGER,
            StartAt DATETIME NOT NULL,
            EndAt DATETIME NOT NULL,
            ActualReturnAt DATETIME,
            RentalDays INTEGER NOT NULL,
            RentalType TEXT NOT NULL DEFAULT 'DAILY',
            RentalHours INTEGER,
            HourlyRate NUMERIC,
            DriverIncluded INTEGER NOT NULL DEFAULT 0,
            HoldExpiresAt DATETIME,
            RentalPricePerDay NUMERIC NOT NULL,
            SecurityDeposit NUMERIC NOT NULL,
            SubTotal NUMERIC NOT NULL,
            TotalAmount NUMERIC NOT NULL,
            CurrencyCode TEXT NOT NULL DEFAULT 'INR',
            Status TEXT NOT NULL DEFAULT 'PENDING',
            RenterNotes TEXT,
            CancellationReason TEXT,
            CancelledAt DATETIME,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UpdatedAt DATETIME,
            RowVersion BLOB NOT NULL DEFAULT X'0000000000000001'
        )
        """,
        """
        CREATE TABLE BookingCharges (
            BookingChargeId INTEGER PRIMARY KEY AUTOINCREMENT,
            BookingId INTEGER NOT NULL,
            ChargeType TEXT NOT NULL,
            Description TEXT,
            Quantity NUMERIC NOT NULL DEFAULT 1,
            UnitPrice NUMERIC NOT NULL,
            Amount NUMERIC NOT NULL,
            IsRefundable INTEGER NOT NULL DEFAULT 0,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE BookingStatusHistory (
            BookingStatusHistoryId INTEGER PRIMARY KEY AUTOINCREMENT,
            BookingId INTEGER NOT NULL,
            PreviousStatus TEXT,
            NewStatus TEXT NOT NULL,
            ChangedBy INTEGER,
            ChangeReason TEXT,
            ChangedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """,
    ]
    for ddl in ddl_statements:
        conn.execute(text(ddl))


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:", future=True).execution_options(
        schema_translate_map=SCHEMA_TRANSLATE_MAP
    )
    with engine.begin() as conn:
        _create_sqlite_schema(conn)
        conn.execute(
            text(
                "INSERT INTO Users (UserId, Email, NormalizedEmail, PasswordHash, FirstName, LastName) "
                "VALUES (1, 'owner@test.in', 'OWNER@TEST.IN', 'hash', 'Ramesh', 'Owner'), "
                "(2, 'farmer@test.in', 'FARMER@TEST.IN', 'hash', 'Suresh', 'Farmer')"
            )
        )
        conn.execute(text("INSERT INTO States (StateId, StateName, StateCode) VALUES (1, 'Karnataka', 'KA')"))
        conn.execute(text("INSERT INTO Districts (DistrictId, StateId, DistrictName) VALUES (1, 1, 'Mandya')"))
        conn.execute(
            text(
                "INSERT INTO Addresses (AddressId, DistrictId, AddressLine1, Locality, PostalCode) "
                "VALUES (1, 1, 'Main Road', 'Maddur', '571428')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO EquipmentCategories (CategoryId, CategoryName, CategorySlug) "
                "VALUES (1, 'Tractors', 'tractors')"
            )
        )

    session = Session(bind=engine, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _seed_equipment(
    db: Session,
    *,
    equipment_id: int = 1,
    rental_model: str = "BOTH",
    rental_price_per_day: Decimal = Decimal("2000.00"),
    rental_price_per_hour: Decimal | None = Decimal("400.00"),
    minimum_rental_hours: int = 2,
    maximum_rental_hours: int | None = 8,
    minimum_rental_days: int = 1,
    maximum_rental_days: int | None = 10,
    driver_included: bool = True,
    operating_hours_start: str | None = "06:00",
    operating_hours_end: str | None = "18:00",
    available_weekdays: str | None = "MON,TUE,WED,THU,FRI,SAT",
    booking_notice_hours: int = 0,
    security_deposit: Decimal = Decimal("1000.00"),
    transportation_charge: Decimal = Decimal("0.00"),
    fuel_charge: Decimal = Decimal("0.00"),
) -> Equipment:
    eq = Equipment(
        equipment_id=equipment_id,
        owner_id=1,
        category_id=1,
        address_id=1,
        equipment_name="John Deere 5050D",
        slug=f"john-deere-{equipment_id}",
        description="50 HP tractor for multi-crop farming.",
        condition="EXCELLENT",
        rental_price_per_day=rental_price_per_day,
        security_deposit=security_deposit,
        minimum_rental_days=minimum_rental_days,
        maximum_rental_days=maximum_rental_days,
        rental_model=rental_model,
        rental_price_per_hour=rental_price_per_hour,
        minimum_rental_hours=minimum_rental_hours,
        maximum_rental_hours=maximum_rental_hours,
        driver_included=driver_included,
        fuel_included=False,
        transportation_included=False,
        additional_hourly_charge=Decimal("0.00"),
        transportation_charge=transportation_charge,
        fuel_charge=fuel_charge,
        operating_hours_start=operating_hours_start,
        operating_hours_end=operating_hours_end,
        available_weekdays=available_weekdays,
        booking_notice_hours=booking_notice_hours,
        status="PUBLISHED",
        is_verified=True,
    )
    db.add(eq)
    db.commit()
    return eq


def _next_monday() -> date:
    today = datetime.now(timezone.utc).date()
    days_ahead = (7 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return today + timedelta(days=days_ahead)


def test_overlapping_and_adjacent_hourly_bookings(db_session: Session) -> None:
    _seed_equipment(db_session, rental_model="HOURLY", minimum_rental_hours=2)
    monday = _next_monday()

    first_req = BookingCreateRequest(
        equipmentId=1,
        rentalType="hourly",
        rentalHours=3,
        startAt=datetime.combine(monday, datetime.min.time()).replace(hour=9),
        endAt=datetime.combine(monday, datetime.min.time()).replace(hour=12),
    )
    created = BookingService.create_booking(db_session, renter_id=2, payload=first_req)
    assert created.RentalType == "HOURLY"
    assert created.RentalHours == 3
    assert created.HourlyRate == 400.0
    assert created.DriverIncluded is True
    assert created.SubTotal == 1200.0
    assert created.TotalAmount == 2200.0  # tax-free by default + 1000 deposit
    assert created.HoldExpiresAt is not None

    # Overlapping [11:00, 13:00) must fail with 409 BOOKING_CONFLICT
    overlap_req = BookingCreateRequest(
        equipmentId=1,
        rentalType="hourly",
        rentalHours=2,
        startAt=datetime.combine(monday, datetime.min.time()).replace(hour=11),
        endAt=datetime.combine(monday, datetime.min.time()).replace(hour=13),
    )
    with pytest.raises(AppException) as exc:
        BookingService.create_booking(db_session, renter_id=2, payload=overlap_req)
    assert exc.value.code == "BOOKING_CONFLICT"
    assert exc.value.status_code == 409

    # Adjacent [12:00, 14:00) must succeed (half-open interval [start, end))
    adjacent_req = BookingCreateRequest(
        equipmentId=1,
        rentalType="hourly",
        rentalHours=2,
        startAt=datetime.combine(monday, datetime.min.time()).replace(hour=12),
        endAt=datetime.combine(monday, datetime.min.time()).replace(hour=14),
    )
    adjacent = BookingService.create_booking(db_session, renter_id=2, payload=adjacent_req)
    assert adjacent.RentalHours == 2


def test_overlapping_and_non_overlapping_daily_bookings(db_session: Session) -> None:
    _seed_equipment(db_session, rental_model="DAILY")
    monday = _next_monday()

    req1 = BookingCreateRequest(
        equipmentId=1,
        rentalType="daily",
        startAt=datetime.combine(monday, datetime.min.time()),
        endAt=datetime.combine(monday + timedelta(days=2), datetime.min.time()),
    )
    b1 = BookingService.create_booking(db_session, renter_id=2, payload=req1)
    assert b1.RentalDays == 2
    assert b1.SubTotal == 4000.0
    assert b1.TotalAmount == 5000.0

    # Overlapping [monday+1, monday+3) fails
    req_overlap = BookingCreateRequest(
        equipmentId=1,
        rentalType="daily",
        startAt=datetime.combine(monday + timedelta(days=1), datetime.min.time()),
        endAt=datetime.combine(monday + timedelta(days=3), datetime.min.time()),
    )
    with pytest.raises(AppException) as exc:
        BookingService.create_booking(db_session, renter_id=2, payload=req_overlap)
    assert exc.value.code == "BOOKING_CONFLICT"

    # Non-overlapping [monday+2, monday+4) succeeds
    req_next = BookingCreateRequest(
        equipmentId=1,
        rentalType="daily",
        startAt=datetime.combine(monday + timedelta(days=2), datetime.min.time()),
        endAt=datetime.combine(monday + timedelta(days=4), datetime.min.time()),
    )
    b2 = BookingService.create_booking(db_session, renter_id=2, payload=req_next)
    assert b2.RentalDays == 2


def test_maintenance_block_prevents_booking_and_appears_in_availability(db_session: Session) -> None:
    _seed_equipment(db_session, rental_model="BOTH", minimum_rental_hours=2)
    monday = _next_monday()

    block = EquipmentAvailabilityBlock(
        equipment_id=1,
        start_at=datetime.combine(monday, datetime.min.time()).replace(hour=10),
        end_at=datetime.combine(monday, datetime.min.time()).replace(hour=13),
        block_type="MAINTENANCE",
        reason="Blade sharpening",
    )
    db_session.add(block)
    db_session.commit()

    req = BookingCreateRequest(
        equipmentId=1,
        rentalType="hourly",
        rentalHours=2,
        startAt=datetime.combine(monday, datetime.min.time()).replace(hour=11),
        endAt=datetime.combine(monday, datetime.min.time()).replace(hour=13),
    )
    with pytest.raises(AppException) as exc:
        BookingService.create_booking(db_session, renter_id=2, payload=req)
    assert exc.value.code == "AVAILABILITY_CONFLICT"
    assert exc.value.status_code == 409

    avail = BookingService.get_equipment_availability(
        db_session, 1, monday, rental_type="hourly", duration_hours=2
    )
    assert len(avail.maintenanceBlocks) == 1
    assert avail.maintenanceBlocks[0]["reason"] == "Blade sharpening"
    assert any(s["reason"] == "MAINTENANCE_BLOCK" for s in avail.unavailableSlots)
    assert any(s["label"] == "06:00 - 08:00" for s in avail.availableSlots)


def test_expired_pending_hold_does_not_block_availability(db_session: Session) -> None:
    _seed_equipment(db_session, rental_model="HOURLY", minimum_rental_hours=2)
    monday = _next_monday()
    slot_start = datetime.combine(monday, datetime.min.time()).replace(hour=9)
    slot_end = datetime.combine(monday, datetime.min.time()).replace(hour=11)

    expired_booking = Booking(
        booking_number="AGR-EXPIRED-001",
        equipment_id=1,
        renter_id=2,
        start_at=slot_start,
        end_at=slot_end,
        rental_days=0,
        rental_type="HOURLY",
        rental_hours=2,
        hourly_rate=Decimal("400.00"),
        driver_included=True,
        hold_expires_at=datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) - timedelta(minutes=1),
        rental_price_per_day=Decimal("2000.00"),
        security_deposit=Decimal("1000.00"),
        sub_total=Decimal("800.00"),
        total_amount=Decimal("1800.00"),
        currency_code="INR",
        status="PENDING",
    )
    db_session.add(expired_booking)
    db_session.commit()

    avail = BookingService.get_equipment_availability(
        db_session, 1, monday, rental_type="hourly", duration_hours=2
    )
    assert avail.bookingConflicts == []
    assert any(s["label"] == "09:00 - 11:00" for s in avail.availableSlots)

    new_req = BookingCreateRequest(
        equipmentId=1,
        rentalType="hourly",
        rentalHours=2,
        startAt=slot_start,
        endAt=slot_end,
    )
    created = BookingService.create_booking(db_session, renter_id=2, payload=new_req)
    assert created.Status == "PENDING"


def test_operating_hours_weekdays_notice_and_past_dates(db_session: Session) -> None:
    _seed_equipment(
        db_session,
        rental_model="BOTH",
        minimum_rental_hours=2,
        operating_hours_start="07:00",
        operating_hours_end="18:00",
        available_weekdays="MON,TUE,WED,THU,FRI",
        booking_notice_hours=4,
    )
    monday = _next_monday()
    sunday = monday + timedelta(days=6)

    # Past date rejected
    past_start = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) - timedelta(hours=2)
    with pytest.raises(AppException) as exc_past:
        BookingService.create_booking(
            db_session,
            renter_id=2,
            payload=BookingCreateRequest(
                equipmentId=1,
                rentalType="hourly",
                rentalHours=2,
                startAt=past_start,
                endAt=past_start + timedelta(hours=2),
            ),
        )
    assert exc_past.value.code == "VALIDATION_ERROR"

    # Notice hours violation rejected
    soon_start = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) + timedelta(hours=1)
    with pytest.raises(AppException) as exc_notice:
        BookingService.create_booking(
            db_session,
            renter_id=2,
            payload=BookingCreateRequest(
                equipmentId=1,
                rentalType="hourly",
                rentalHours=2,
                startAt=soon_start,
                endAt=soon_start + timedelta(hours=2),
            ),
        )
    assert exc_notice.value.code == "BOOKING_NOTICE_VIOLATION"

    # Outside operating hours (05:00 - 07:00) rejected
    with pytest.raises(AppException) as exc_hours:
        BookingService.create_booking(
            db_session,
            renter_id=2,
            payload=BookingCreateRequest(
                equipmentId=1,
                rentalType="hourly",
                rentalHours=2,
                startAt=datetime.combine(monday, datetime.min.time()).replace(hour=5),
                endAt=datetime.combine(monday, datetime.min.time()).replace(hour=7),
            ),
        )
    assert exc_hours.value.code == "OUTSIDE_OPERATING_HOURS"

    # Outside available weekdays (Sunday) rejected
    with pytest.raises(AppException) as exc_day:
        BookingService.create_booking(
            db_session,
            renter_id=2,
            payload=BookingCreateRequest(
                equipmentId=1,
                rentalType="hourly",
                rentalHours=2,
                startAt=datetime.combine(sunday, datetime.min.time()).replace(hour=9),
                endAt=datetime.combine(sunday, datetime.min.time()).replace(hour=11),
            ),
        )
    assert exc_day.value.code == "OUTSIDE_AVAILABLE_WEEKDAYS"


def test_anonymized_booking_conflicts_no_pii(db_session: Session) -> None:
    _seed_equipment(db_session, rental_model="HOURLY", minimum_rental_hours=2)
    monday = _next_monday()

    BookingService.create_booking(
        db_session,
        renter_id=2,
        payload=BookingCreateRequest(
            equipmentId=1,
            rentalType="hourly",
            rentalHours=2,
            startAt=datetime.combine(monday, datetime.min.time()).replace(hour=10),
            endAt=datetime.combine(monday, datetime.min.time()).replace(hour=12),
        ),
    )

    avail = BookingService.get_equipment_availability(
        db_session, 1, monday, rental_type="hourly", duration_hours=2
    )
    assert len(avail.bookingConflicts) == 1
    conflict = avail.bookingConflicts[0]
    assert set(conflict.keys()) == {"startAt", "endAt", "status"}
    assert conflict["status"] == "PENDING"
