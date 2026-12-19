from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.database import Base
from app.dependencies.db import get_db
from app.engines.nl_parser import ParsedSearchFilters, parse_natural_language_query
from app.engines.pricing import BookingChargeInput, calculate_rental_cost
from app.main import app
from app.models.tables import (
    Address,
    Booking,
    Crop,
    CropOperation,
    District,
    Equipment,
    EquipmentAvailabilityBlock,
    EquipmentCategory,
    OperationEquipmentCategory,
    State,
)


# ── 1. Natural Language Parser Tests ──────────────────────────────────────────


def test_nl_parser_tractor_coimbatore_budget() -> None:
    parsed = parse_natural_language_query(
        "Find a tractor near Coimbatore under 1500 per day for 3 days"
    )
    assert isinstance(parsed, ParsedSearchFilters)
    assert parsed.category_slug == "tractors"
    assert parsed.location == "Coimbatore"
    assert parsed.state_code == "TN"
    assert parsed.max_price_per_day == Decimal("1500")
    assert parsed.rental_days == 3


def test_nl_parser_paddy_field_preparation() -> None:
    parsed = parse_natural_language_query("I need equipment for preparing my paddy field")
    assert parsed.crop == "Paddy (Rice)"
    assert parsed.operation_keyword == "LAND_PREP"
    assert parsed.category_slug is None


def test_nl_parser_sql_injection_safety_via_endpoint(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/search/parse",
        json={"query": "rotavator in Mandya; DROP TABLE market.Equipment; -- under 2000/day"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["filters"]["categorySlug"] == "rotavators"
    assert data["filters"]["location"] == "Mandya"
    assert Decimal(str(data["filters"]["maxPricePerDay"])) == Decimal("2000")


# ── 2. Live AgriRentDB Crop-Operation Lookup Tests ────────────────────────────


def test_live_db_paddy_crop_operation_lookup_recommend(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/recommend",
        json={"crop": "Paddy"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["cropResolved"] == "Paddy (Rice)"
    slugs = {cat["categorySlug"] for cat in data["recommendedCategories"]}
    # Verified seeded mappings in AgriRentDB for Paddy (Rice):
    # LAND_PREP -> tractors, ploughs, laser-land-levelers; PUDDLING -> rotavators, tractors
    assert "tractors" in slugs
    assert "rotavators" in slugs
    assert "ploughs" in slugs
    assert "paddy-transplanters" in slugs


def test_live_db_dryland_crop_includes_cultivators_rotavators_tractors(
    client: TestClient,
) -> None:
    resp = client.post(
        "/api/v1/recommend",
        json={"crop": "Wheat", "operationKeyword": "SEEDBED_PREP"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["cropResolved"] == "Wheat"
    slugs = {cat["categorySlug"] for cat in data["recommendedCategories"]}
    assert {"rotavators", "cultivators", "tractors"}.issubset(slugs)


def test_live_db_natural_language_search_paddy_field_prep(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/search",
        json={"query": "I need equipment for preparing my paddy field"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["parsedFilters"]["crop"] == "Paddy (Rice)"
    assert data["parsedFilters"]["operationKeyword"] == "LAND_PREP"
    slugs = {cat["categorySlug"] for cat in data["recommendedCategories"]}
    assert "tractors" in slugs
    assert "ploughs" in slugs


# ── 3. Deterministic Pricing Breakdown Tests ──────────────────────────────────


def test_deterministic_pricing_breakdown_calculation() -> None:
    cfg = Settings(PRICING_GST_BPS=1800, PRICING_SERVICE_FEE_BPS=0)
    breakdown = calculate_rental_cost(
        rental_price_per_day=Decimal("1500.00"),
        rental_days=3,
        security_deposit=Decimal("2000.00"),
        booking_charges=[
            BookingChargeInput(
                charge_type="DELIVERY",
                description="Farm gate delivery",
                amount=Decimal("500.00"),
            ),
            BookingChargeInput(
                charge_type="DISCOUNT",
                description="Seasonal discount",
                amount=Decimal("200.00"),
            ),
        ],
        include_tax=True,
        settings=cfg,
    )
    # Base: 1500 * 3 = 4500.00; + 500 delivery - 200 discount = 4800.00 taxable
    # GST 18% of 4800.00 = 864.00; net rental = 5664.00; + 2000 deposit = 7664.00
    assert breakdown.base_rental_amount == Decimal("4500.00")
    assert breakdown.booking_charges_total == Decimal("500.00")
    assert breakdown.discount_total == Decimal("200.00")
    assert breakdown.taxable_amount == Decimal("4800.00")
    assert breakdown.tax_amount == Decimal("864.00")
    assert breakdown.net_rental_cost == Decimal("5664.00")
    assert breakdown.total_payable == Decimal("7664.00")


def test_pricing_estimate_endpoint(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/pricing/estimate",
        json={
            "rentalPricePerDay": "1200.00",
            "rentalDays": 2,
            "securityDeposit": "1000.00",
            "bookingCharges": [
                {"chargeType": "PICKUP", "description": "Operator pickup", "amount": "300.00"}
            ],
            "includeTax": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    # Base 2400 + 300 = 2700; 18% GST = 486; net = 3186; total with 1000 deposit = 4186
    assert Decimal(data["baseRentalAmount"]) == Decimal("2400.00")
    assert Decimal(data["taxAmount"]) == Decimal("486.00")
    assert Decimal(data["totalPayable"]) == Decimal("4186.00")


def test_pricing_estimate_rejects_missing_owner_rate(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/pricing/estimate",
        json={"rentalDays": 2},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


# ── 4. Regional Agricultural Context & Disclosure Tests ───────────────────────


def test_agri_context_covered_district_tn_coimbatore(client: TestClient) -> None:
    resp = client.get(
        "/api/v1/agriculture/context",
        params={"state_code": "TN", "district": "Coimbatore", "crop": "Paddy"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["stateCode"] == "TN"
    assert data["district"] == "Coimbatore"
    assert data["districtCovered"] is True
    assert data["coverageStatus"] == "DISTRICT_COVERED"
    assert len(data["seasons"]) == 3
    assert data["cropResolved"] == "Paddy (Rice)"
    assert len(data["cropOperations"]) == 8
    assert "Krishi Vigyan Kendra" in data["agronomicDisclaimer"]


def test_agri_context_unseeded_district_discloses_uncertainty(client: TestClient) -> None:
    resp = client.get(
        "/api/v1/agriculture/context",
        params={"state_code": "KA", "district": "Kolar"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["stateCode"] == "KA"
    assert data["districtCovered"] is False
    assert data["coverageStatus"] == "STATE_LEVEL_FALLBACK"
    assert any("unavailable" in item.lower() for item in data["limitations"])
    assert "unavailable" in data["uncertaintyDisclosure"].lower()


def test_agri_context_outside_ka_tn_kl_discloses_limitation(client: TestClient) -> None:
    resp = client.get(
        "/api/v1/agriculture/context",
        params={"state_code": "PB", "crop": "Coconut"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["coverageStatus"] == "OUTSIDE_REGIONAL_CURATION"
    assert any("KA" in msg and "TN" in msg and "KL" in msg for msg in data["limitations"])
    assert any("Coconut" in msg for msg in data["limitations"])


def test_agri_context_kl_palakkad(client: TestClient) -> None:
    resp = client.get(
        "/api/v1/agriculture/context",
        params={"stateCode": "KL", "district": "Palakkad"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["stateCode"] == "KL"
    assert data["district"] == "Palakkad"
    assert data["coverageStatus"] == "DISTRICT_COVERED"
    assert "Virippu" in data["seasons"][0]["name"]


# ── 5. Availability Exclusion & 10-Step Ranking Tests (Isolated DB) ───────────


@pytest.fixture()
def isolated_seeded_db() -> Session:  # type: ignore[misc]
    """Create an isolated in-memory SQLite session simulating AgriRentDB schemas."""
    schema_map = {
        "core": "main",
        "market": "main",
        "agri": "main",
        "booking": "main",
        "engagement": "main",
    }
    sqlite_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": schema_map},
    )

    @event.listens_for(sqlite_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn: object, _: object) -> None:
        cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=OFF")
        cursor.close()

    with sqlite_engine.begin() as conn:
        Base.metadata.create_all(bind=conn)

    TestingSession = sessionmaker(bind=sqlite_engine, autocommit=False, autoflush=False)
    session = TestingSession()

    # Seed reference & test listings
    tn = State(StateId=2, StateCode="TN", StateName="Tamil Nadu", StateType="STATE", IsActive=True)
    coimbatore = District(
        DistrictId=3, StateId=2, DistrictCode="CBE", DistrictName="Coimbatore", IsActive=True
    )
    addr = Address(
        AddressId=101,
        UserId=10,
        AddressType="PICKUP",
        AddressLine1="Pollachi Road",
        DistrictId=3,
        PostalCode="641001",
        Latitude=Decimal("11.016800"),
        Longitude=Decimal("76.955800"),
        IsDefault=True,
        IsActive=True,
    )
    cat_tractor = EquipmentCategory(
        CategoryId=1,
        ParentCategoryId=None,
        CategoryName="Tractors",
        CategorySlug="tractors",
        IsActive=True,
    )
    cat_rotavator = EquipmentCategory(
        CategoryId=3,
        ParentCategoryId=None,
        CategoryName="Rotavators",
        CategorySlug="rotavators",
        IsActive=True,
    )
    crop_paddy = Crop(
        CropId=1, CropName="Paddy (Rice)", ScientificName="Oryza sativa", CropType="CEREAL", IsActive=True
    )
    op_puddling = CropOperation(
        CropOperationId=2,
        CropId=1,
        OperationName="Wet Puddling & Field Smoothening",
        OperationCode="PUDDLING",
        SequenceOrder=2,
        IsActive=True,
    )
    oec_rot = OperationEquipmentCategory(
        OperationEquipmentCategoryId=1,
        CropOperationId=2,
        CategoryId=3,
        IsRecommended=True,
        Priority=1,
    )
    oec_trac = OperationEquipmentCategory(
        OperationEquipmentCategoryId=2,
        CropOperationId=2,
        CategoryId=1,
        IsRecommended=True,
        Priority=2,
    )

    # Eq 1: Available, published, verified Tractor
    eq_available = Equipment(
        EquipmentId=1,
        OwnerId=10,
        CategoryId=1,
        AddressId=101,
        EquipmentName="Mahindra 575 DI Tractor",
        Slug="mahindra-575-di-tractor",
        Description="45 HP tractor",
        Condition="EXCELLENT",
        RentalPricePerDay=Decimal("1400.00"),
        SecurityDeposit=Decimal("2000.00"),
        MinimumRentalDays=1,
        MaximumRentalDays=15,
        Status="PUBLISHED",
        IsVerified=True,
    )
    # Eq 2: Published, verified Rotavator BUT has an EquipmentAvailabilityBlock
    eq_blocked = Equipment(
        EquipmentId=2,
        OwnerId=10,
        CategoryId=3,
        AddressId=101,
        EquipmentName="Shaktiman 6ft Rotavator",
        Slug="shaktiman-6ft-rotavator",
        Description="Heavy duty rotavator",
        Condition="GOOD",
        RentalPricePerDay=Decimal("1100.00"),
        SecurityDeposit=Decimal("1000.00"),
        MinimumRentalDays=1,
        MaximumRentalDays=10,
        Status="PUBLISHED",
        IsVerified=True,
    )
    # Eq 3: Published, verified Tractor BUT has an overlapping CONFIRMED booking
    eq_booked = Equipment(
        EquipmentId=3,
        OwnerId=10,
        CategoryId=1,
        AddressId=101,
        EquipmentName="John Deere 5050D Tractor",
        Slug="john-deere-5050d-tractor",
        Description="50 HP tractor",
        Condition="NEW",
        RentalPricePerDay=Decimal("1450.00"),
        SecurityDeposit=Decimal("2500.00"),
        MinimumRentalDays=1,
        MaximumRentalDays=30,
        Status="PUBLISHED",
        IsVerified=True,
    )
    # Eq 4: DRAFT / unverified (must never appear)
    eq_draft = Equipment(
        EquipmentId=4,
        OwnerId=10,
        CategoryId=1,
        AddressId=101,
        EquipmentName="Unverified Draft Tractor",
        Slug="unverified-draft-tractor",
        Description="Draft only",
        Condition="GOOD",
        RentalPricePerDay=Decimal("900.00"),
        SecurityDeposit=Decimal("500.00"),
        MinimumRentalDays=1,
        MaximumRentalDays=10,
        Status="DRAFT",
        IsVerified=False,
    )

    req_start = datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc).replace(tzinfo=None)
    req_end = req_start + timedelta(days=2)

    avail_block = EquipmentAvailabilityBlock(
        AvailabilityBlockId=1,
        EquipmentId=2,
        StartAt=req_start,
        EndAt=req_end,
        BlockType="MAINTENANCE",
        Reason="Blade servicing",
    )
    confirmed_booking = Booking(
        BookingId=1,
        BookingNumber="BK-2026-0001",
        EquipmentId=3,
        RenterId=20,
        StartAt=req_start - timedelta(hours=4),
        EndAt=req_end + timedelta(hours=4),
        RentalDays=3,
        RentalPricePerDay=Decimal("1450.00"),
        SecurityDeposit=Decimal("2500.00"),
        SubTotal=Decimal("4350.00"),
        TotalAmount=Decimal("5133.00"),
        Status="CONFIRMED",
    )

    session.add_all(
        [
            tn,
            coimbatore,
            addr,
            cat_tractor,
            cat_rotavator,
            crop_paddy,
            op_puddling,
            oec_rot,
            oec_trac,
            eq_available,
            eq_blocked,
            eq_booked,
            eq_draft,
            avail_block,
            confirmed_booking,
        ]
    )
    session.commit()
    try:
        yield session
    finally:
        session.close()
        sqlite_engine.dispose()


def test_recommendation_excludes_blocked_and_booked_equipment(
    isolated_seeded_db: Session,
) -> None:
    def _override_db() -> Session:  # type: ignore[misc]
        yield isolated_seeded_db

    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as local_client:
            resp = local_client.post(
                "/api/v1/recommend",
                json={
                    "crop": "Paddy",
                    "operationKeyword": "PUDDLING",
                    "location": "Coimbatore",
                    "maxPricePerDay": "1500.00",
                    "startAt": "2026-12-22T08:00:00Z",
                    "endAt": "2026-12-24T08:00:00Z",
                },
            )
        assert resp.status_code == 200
        data = resp.json()["data"]

        # Only EquipmentId 1 (Mahindra 575 DI Tractor) is conflict-free & published/verified
        rec_ids = [item["equipmentId"] for item in data["recommendations"]]
        assert rec_ids == [1]
        rec = data["recommendations"][0]
        assert rec["immediatelyBookable"] is True
        assert rec["availabilityStatus"] == "AVAILABLE"
        assert rec["scoreBreakdown"]["scoreType"] == "DETERMINISTIC_RANKING_RUBRIC"
        assert len(rec["reasons"]) >= 3

        # Equipment 2 (MAINTENANCE block) and 3 (CONFIRMED booking) MUST NOT be immediately bookable
        unavail_by_id = {item["equipmentId"]: item for item in data["unavailableAlternatives"]}
        assert set(unavail_by_id.keys()) == {2, 3}
        assert unavail_by_id[2]["immediatelyBookable"] is False
        assert unavail_by_id[2]["availabilityStatus"] == "UNAVAILABLE_FOR_DATES"
        assert "MAINTENANCE" in unavail_by_id[2]["conflictReason"]
        assert unavail_by_id[3]["immediatelyBookable"] is False
        assert "CONFIRMED" in unavail_by_id[3]["conflictReason"]

        # Equipment 4 (DRAFT, IsVerified=False) must never appear at all
        assert 4 not in rec_ids and 4 not in unavail_by_id
    finally:
        app.dependency_overrides.clear()


def test_nl_search_end_to_end_and_db_pricing_estimate(
    isolated_seeded_db: Session,
) -> None:
    def _override_db() -> Session:  # type: ignore[misc]
        yield isolated_seeded_db

    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as local_client:
            search_resp = local_client.post(
                "/api/v1/search",
                json={
                    "query": "Find a tractor near Coimbatore under 1500 per day",
                    "startAt": "2026-12-22T08:00:00Z",
                    "endAt": "2026-12-24T08:00:00Z",
                },
            )
            assert search_resp.status_code == 200
            search_data = search_resp.json()["data"]
            assert search_data["parsedFilters"]["categorySlug"] == "tractors"
            assert search_data["parsedFilters"]["location"] == "Coimbatore"
            assert [r["equipmentId"] for r in search_data["recommendations"]] == [1]

            price_resp = local_client.post(
                "/api/v1/pricing/estimate",
                json={"equipmentId": 1, "rentalDays": 2},
            )
            assert price_resp.status_code == 200
            price_data = price_resp.json()["data"]
            assert price_data["priceSource"] == "DATABASE_LISTING"
            assert Decimal(price_data["rentalPricePerDay"]) == Decimal("1400.00")
            assert Decimal(price_data["baseRentalAmount"]) == Decimal("2800.00")
            assert Decimal(price_data["securityDeposit"]) == Decimal("2000.00")
    finally:
        app.dependency_overrides.clear()
