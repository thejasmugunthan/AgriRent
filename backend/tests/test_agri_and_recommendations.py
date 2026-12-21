from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sys
from pathlib import Path
from typing import Generator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.engines.agri_context import SUPPORTED_CROPS, get_regional_agri_context
from app.engines.nl_parser import parse_natural_language_query, summarize_applied_filters
from app.engines.recommendation import RecommendationRequest, recommend_equipment
from app.engines.tables import (
    Address,
    Booking,
    Crop,
    CropOperation,
    District,
    Equipment,
    EquipmentAvailabilityBlock,
    EquipmentCategory,
    IntelligenceBase,
    OperationEquipmentCategory,
    Review,
    State,
)


def _make_sqlite_session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _attach_schemas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        for schema_name in ("core", "agri", "market", "booking", "engagement"):
            cursor.execute(f"ATTACH DATABASE ':memory:' AS {schema_name}")
        cursor.close()

    IntelligenceBase.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _seed_recommendation_data(db: Session) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    db.add(State(StateId=1, StateCode="KA", StateName="Karnataka", StateType="STATE", IsActive=True))
    db.add(State(StateId=2, StateCode="TN", StateName="Tamil Nadu", StateType="STATE", IsActive=True))
    db.add(District(DistrictId=1, StateId=1, DistrictCode="MYD", DistrictName="Mandya", IsActive=True))
    db.add(District(DistrictId=2, StateId=2, DistrictCode="CBE", DistrictName="Coimbatore", IsActive=True))

    db.add(
        Address(
            AddressId=1,
            UserId=10,
            AddressType="BUSINESS",
            AddressLine1="Plot 10, Canal Road",
            DistrictId=1,
            PostalCode="571401",
            Latitude=Decimal("12.521800"),
            Longitude=Decimal("76.895100"),
            IsDefault=True,
            IsActive=True,
        )
    )
    db.add(
        Address(
            AddressId=2,
            UserId=11,
            AddressType="BUSINESS",
            AddressLine1="Avinashi Road",
            DistrictId=2,
            PostalCode="641001",
            Latitude=Decimal("11.016800"),
            Longitude=Decimal("76.955800"),
            IsDefault=True,
            IsActive=True,
        )
    )

    db.add(Crop(CropId=1, CropName="Paddy (Rice)", ScientificName="Oryza sativa", CropType="CEREAL", IsActive=True))
    db.add(
        CropOperation(
            CropOperationId=1,
            CropId=1,
            OperationName="Wet Puddling",
            OperationCode="PUDDLING",
            Description="Wetland soil puddling",
            SequenceOrder=1,
            IsActive=True,
        )
    )
    db.add(EquipmentCategory(CategoryId=1, ParentCategoryId=None, CategoryName="Rotavators", CategorySlug="rotavators", IsActive=True))
    db.add(
        OperationEquipmentCategory(
            OperationEquipmentCategoryId=1,
            CropOperationId=1,
            CategoryId=1,
            IsRecommended=True,
            Priority=1,
        )
    )

    # 201: Hourly + Daily (BOTH), with driver, Rs. 600/hr, Rs. 2400/day, EXCELLENT, has expired PENDING hold
    db.add(
        Equipment(
            EquipmentId=201,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Shaktiman Wetland Rotavator",
            Slug="shaktiman-wetland-rotavator",
            Description="Wetland puddling unit",
            Condition="EXCELLENT",
            RentalModel="BOTH",
            RentalPricePerDay=Decimal("2400.00"),
            RentalPricePerHour=Decimal("600.00"),
            MinimumRentalDays=1,
            MaximumRentalDays=15,
            MinimumRentalHours=2,
            MaximumRentalHours=8,
            DriverIncluded=True,
            FuelIncluded=True,
            TransportationIncluded=False,
            TransportationCharge=Decimal("200.00"),
            SecurityDeposit=Decimal("1000.00"),
            OperatingHoursStart="06:00",
            OperatingHoursEnd="18:00",
            Status="PUBLISHED",
            IsVerified=True,
        )
    )
    # 202: DAILY only, without driver, Rs. 1500/day, GOOD, has active CONFIRMED booking on 2027-03-10..2027-03-12
    db.add(
        Equipment(
            EquipmentId=202,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Fieldking Daily Rotavator",
            Slug="fieldking-daily-rotavator",
            Description="Self-drive daily rotavator",
            Condition="GOOD",
            RentalModel="DAILY",
            RentalPricePerDay=Decimal("1500.00"),
            RentalPricePerHour=None,
            MinimumRentalDays=1,
            MaximumRentalDays=10,
            DriverIncluded=False,
            SecurityDeposit=Decimal("1000.00"),
            Status="PUBLISHED",
            IsVerified=True,
        )
    )
    # 203: HOURLY only, with driver, Rs. 900/hr (higher price), has non-expired PENDING hold on 2027-03-10..2027-03-12
    db.add(
        Equipment(
            EquipmentId=203,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Premium Hourly Rotavator",
            Slug="premium-hourly-rotavator",
            Description="Hourly operator unit",
            Condition="NEW",
            RentalModel="HOURLY",
            RentalPricePerDay=Decimal("3500.00"),
            RentalPricePerHour=Decimal("900.00"),
            MinimumRentalDays=1,
            MinimumRentalHours=1,
            MaximumRentalHours=12,
            DriverIncluded=True,
            SecurityDeposit=Decimal("500.00"),
            Status="PUBLISHED",
            IsVerified=True,
        )
    )
    # 204: HOURLY only, without driver, Rs. 500/hr, in Mandya, has maintenance block on 2027-03-20..2027-03-22
    db.add(
        Equipment(
            EquipmentId=204,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Self-Operate Mini Rotavator",
            Slug="self-operate-mini-rotavator",
            Description="Compact unit without driver",
            Condition="GOOD",
            RentalModel="HOURLY",
            RentalPricePerDay=Decimal("1800.00"),
            RentalPricePerHour=Decimal("500.00"),
            MinimumRentalDays=1,
            MinimumRentalHours=2,
            MaximumRentalHours=6,
            DriverIncluded=False,
            SecurityDeposit=Decimal("500.00"),
            Status="PUBLISHED",
            IsVerified=True,
        )
    )

    # Expired PENDING booking on 201 (must NOT block)
    db.add(
        Booking(
            BookingId=1,
            BookingNumber="AGR-EXP-001",
            EquipmentId=201,
            RenterId=99,
            StartAt=datetime(2027, 3, 10, 8, 0, 0),
            EndAt=datetime(2027, 3, 10, 12, 0, 0),
            RentalDays=1,
            RentalType="HOURLY",
            RentalHours=4,
            HourlyRate=Decimal("600.00"),
            DriverIncluded=True,
            HoldExpiresAt=now - timedelta(minutes=10),
            RentalPricePerDay=Decimal("2400.00"),
            SecurityDeposit=Decimal("1000.00"),
            SubTotal=Decimal("2400.00"),
            TotalAmount=Decimal("3400.00"),
            Status="PENDING",
        )
    )
    # Active CONFIRMED booking on 202
    db.add(
        Booking(
            BookingId=2,
            BookingNumber="AGR-CONF-002",
            EquipmentId=202,
            RenterId=99,
            StartAt=datetime(2027, 3, 10, 0, 0, 0),
            EndAt=datetime(2027, 3, 12, 0, 0, 0),
            RentalDays=2,
            RentalType="DAILY",
            RentalPricePerDay=Decimal("1500.00"),
            SecurityDeposit=Decimal("1000.00"),
            SubTotal=Decimal("3000.00"),
            TotalAmount=Decimal("4000.00"),
            Status="CONFIRMED",
        )
    )
    # Non-expired PENDING hold on 203 (MUST block)
    db.add(
        Booking(
            BookingId=3,
            BookingNumber="AGR-HOLD-003",
            EquipmentId=203,
            RenterId=99,
            StartAt=datetime(2027, 3, 10, 8, 0, 0),
            EndAt=datetime(2027, 3, 10, 12, 0, 0),
            RentalDays=1,
            RentalType="HOURLY",
            RentalHours=4,
            HourlyRate=Decimal("900.00"),
            DriverIncluded=True,
            HoldExpiresAt=now + timedelta(minutes=15),
            RentalPricePerDay=Decimal("3500.00"),
            SecurityDeposit=Decimal("500.00"),
            SubTotal=Decimal("3600.00"),
            TotalAmount=Decimal("4100.00"),
            Status="PENDING",
        )
    )
    # Maintenance block on 204
    db.add(
        EquipmentAvailabilityBlock(
            AvailabilityBlockId=1,
            EquipmentId=204,
            StartAt=datetime(2027, 3, 20, 0, 0, 0),
            EndAt=datetime(2027, 3, 22, 0, 0, 0),
            BlockType="MAINTENANCE",
            Reason="Gearbox service",
        )
    )
    for idx, rating in enumerate((5, 5, 4), start=1):
        db.add(Review(ReviewId=idx, BookingId=1, EquipmentId=201, Rating=rating, IsVerified=True, IsVisible=True))
    db.commit()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    factory = _make_sqlite_session_factory()
    db = factory()
    _seed_recommendation_data(db)
    try:
        yield db
    finally:
        db.close()


def test_nl_parser_hourly_driver_and_time_of_day() -> None:
    parsed = parse_natural_language_query(
        "Need rotavator for paddy puddling in Mandya with driver for 3 hours under Rs. 700/hour tomorrow morning"
    )
    assert parsed.parser_mode == "DETERMINISTIC_STRUCTURED"
    assert parsed.category_slug == "rotavators"
    assert parsed.crop == "Paddy (Rice)"
    assert parsed.operation_keyword == "PUDDLING"
    assert parsed.location == "Mandya"
    assert parsed.state_code == "KA"
    assert parsed.rental_model_hint == "HOURLY"
    assert parsed.driver_required is True
    assert parsed.rental_hours == 3
    assert parsed.max_price_per_hour == Decimal("700")
    assert parsed.max_price_per_day is None
    assert parsed.time_of_day_hint == "tomorrow morning"

    chips = summarize_applied_filters(parsed)
    assert "rentalModel:HOURLY" in chips
    assert "driver:with_driver" in chips
    assert "rentalHours:3" in chips
    assert "timeOfDay:tomorrow morning" in chips


def test_nl_parser_daily_without_driver_and_new_crops() -> None:
    parsed = parse_natural_language_query(
        "tractor without driver for turmeric in Erode daily under 2200/day for 4 days"
    )
    assert parsed.parser_mode == "DETERMINISTIC_STRUCTURED"
    assert parsed.crop == "Turmeric"
    assert parsed.location == "Erode"
    assert parsed.state_code == "TN"
    assert parsed.rental_model_hint == "DAILY"
    assert parsed.driver_required is False
    assert parsed.rental_days == 4
    assert parsed.max_price_per_day == Decimal("2200")


def test_regional_agri_context_covers_12_crops_and_uncertainty_labels() -> None:
    assert len(SUPPORTED_CROPS) == 12
    for crop_name in (
        "Paddy",
        "Ragi",
        "Maize",
        "Sugarcane",
        "Groundnut",
        "Cotton",
        "Banana",
        "Coconut",
        "Arecanut",
        "Turmeric",
        "Pulses",
        "Vegetables",
    ):
        res = get_regional_agri_context(None, state_code="KA", district="Mandya", crop=crop_name)
        assert res.crop_guidance is not None
        assert res.crop_guidance.guidance_scope == "DISTRICT_CALIBRATED"
        assert res.crop_guidance.is_general_regional_guidance is False
        assert res.crop_guidance.season
        assert res.crop_guidance.sowing_period
        assert res.crop_guidance.soil_suitability
        assert res.crop_guidance.irrigation_requirements
        assert len(res.crop_guidance.crop_growth_stage) >= 3
        phases = {op.phase for op in res.crop_guidance.agricultural_operations}
        assert {"LAND_PREP", "SOWING", "MAINTENANCE", "HARVEST_POST_HARVEST"}.issubset(phases)
        for op in res.crop_guidance.agricultural_operations:
            assert op.recommended_equipment
            assert op.expected_operation_duration
            assert op.safety_instructions
            assert op.suggested_rental_model in {
                "HOURLY_WITH_DRIVER",
                "DAILY_WITHOUT_DRIVER",
                "HOURLY_OR_DAILY",
            }
        assert any("ICAR" in s for s in res.citation_sources)

    # Uncovered district -> explicitly labeled general regional guidance
    fallback = get_regional_agri_context(None, state_code="KL", district="UnknownTaluk", crop="Arecanut")
    assert fallback.coverage_status == "STATE_LEVEL_FALLBACK"
    assert fallback.guidance_level == "GENERAL_REGIONAL_GUIDANCE"
    assert fallback.crop_guidance is not None
    assert fallback.crop_guidance.is_general_regional_guidance is True
    assert "general regional guidance" in fallback.uncertainty_disclosure.lower()

    # Outside KA/TN/KL -> extensible with explicit limitation
    outside = get_regional_agri_context(None, state_code="MH", crop="Cotton")
    assert outside.coverage_status == "OUTSIDE_REGIONAL_CURATION"
    assert outside.crop_guidance is not None
    assert outside.crop_guidance.is_general_regional_guidance is True
    assert any("KVK" in s or "ICAR" in s for s in outside.citation_sources)


def test_recommendation_hourly_driver_budget_and_availability(db_session: Session) -> None:
    # Request hourly with driver for 4 hours on 2027-03-10 09:00..13:00
    # 201 has expired PENDING hold -> AVAILABLE & immediately_bookable=True
    # 203 has non-expired PENDING hold -> UNAVAILABLE_FOR_DATES & immediately_bookable=False
    # 202 is DAILY only -> excluded
    # 204 is without driver -> excluded
    resp = recommend_equipment(
        db_session,
        RecommendationRequest(
            crop="Paddy",
            operation_keyword="PUDDLING",
            district="Mandya",
            rental_model="HOURLY",
            driver_required=True,
            rental_hours=4,
            start_at=datetime(2027, 3, 10, 9, 0, 0),
            end_at=datetime(2027, 3, 10, 13, 0, 0),
        ),
    )
    assert [r.equipment_id for r in resp.recommendations] == [201]
    assert resp.recommendations[0].immediately_bookable is True
    assert resp.recommendations[0].availability_status == "AVAILABLE"
    assert resp.recommendations[0].rental_model == "BOTH"
    assert resp.recommendations[0].driver_included is True
    assert resp.recommendations[0].pricing_summary.rental_type == "hourly"

    assert [u.equipment_id for u in resp.unavailable_alternatives] == [203]
    assert resp.unavailable_alternatives[0].immediately_bookable is False
    assert resp.unavailable_alternatives[0].availability_status == "UNAVAILABLE_FOR_DATES"

    # Without dates, nothing can be immediately_bookable=True
    no_dates = recommend_equipment(
        db_session,
        RecommendationRequest(
            crop="Paddy",
            district="Mandya",
            rental_model="HOURLY",
            max_price_per_hour=Decimal("650"),
        ),
    )
    assert {r.equipment_id for r in no_dates.recommendations} == {201, 204}
    assert all(r.immediately_bookable is False for r in no_dates.recommendations)
    assert all(r.availability_status == "DATES_NOT_SPECIFIED" for r in no_dates.recommendations)
    # 201 has better condition + 3 reviews so should rank >= 204 or both present
    assert no_dates.recommendations[0].equipment_id == 201
