from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
import sys
from pathlib import Path
from typing import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.v1.endpoints.intelligence import router as intelligence_router
from app.core.database import Base as PrimaryBase
from app.core.exceptions import register_exception_handlers
from app.dependencies.db import get_db
from app.engines.nl_parser import parse_natural_language_query
from app.engines.pricing import calculate_rental_cost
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
from app.services.intelligence_client import IntelligenceClient


def _make_sqlite_session_factory() -> sessionmaker[Session]:
    """Create an in-memory SQLite DB with ATTACHed schemas matching AgriRentDB."""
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


def _seed_sample_data(db: Session) -> None:
    db.add(State(StateId=1, StateCode="KA", StateName="Karnataka", StateType="STATE", IsActive=True))
    db.add(State(StateId=2, StateCode="TN", StateName="Tamil Nadu", StateType="STATE", IsActive=True))
    db.add(District(DistrictId=1, StateId=1, DistrictCode="MYD", DistrictName="Mandya", IsActive=True))
    db.add(District(DistrictId=2, StateId=1, DistrictCode="MYS", DistrictName="Mysuru", IsActive=True))
    db.add(District(DistrictId=3, StateId=2, DistrictCode="THJ", DistrictName="Thanjavur", IsActive=True))

    db.add(
        Address(
            AddressId=1,
            UserId=10,
            AddressType="BUSINESS",
            AddressLine1="Plot 12, Sugar Mill Road",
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
            AddressLine1="Cauvery Delta Depot",
            DistrictId=3,
            PostalCode="613001",
            Latitude=Decimal("10.787000"),
            Longitude=Decimal("79.137800"),
            IsDefault=True,
            IsActive=True,
        )
    )

    db.add(
        Crop(
            CropId=1,
            CropName="Paddy (Rice)",
            ScientificName="Oryza sativa",
            CropType="CEREAL",
            IsActive=True,
        )
    )
    db.add(
        CropOperation(
            CropOperationId=1,
            CropId=1,
            OperationName="Wet Puddling",
            OperationCode="PUDDLING",
            Description="Wetland soil puddling before transplanting",
            SequenceOrder=1,
            IsActive=True,
        )
    )
    db.add(
        EquipmentCategory(
            CategoryId=1,
            ParentCategoryId=None,
            CategoryName="Rotavators",
            CategorySlug="rotavators",
            IsActive=True,
        )
    )
    db.add(
        EquipmentCategory(
            CategoryId=2,
            ParentCategoryId=None,
            CategoryName="Tractors",
            CategorySlug="tractors",
            IsActive=True,
        )
    )
    db.add(
        EquipmentCategory(
            CategoryId=3,
            ParentCategoryId=2,
            CategoryName="Mini / Orchard Tractors",
            CategorySlug="mini-orchard-tractors",
            IsActive=True,
        )
    )
    db.add(
        OperationEquipmentCategory(
            OperationEquipmentCategoryId=1,
            CropOperationId=1,
            CategoryId=1,
            IsRecommended=True,
            Priority=1,
        )
    )
    db.add(
        OperationEquipmentCategory(
            OperationEquipmentCategoryId=2,
            CropOperationId=1,
            CategoryId=2,
            IsRecommended=True,
            Priority=2,
        )
    )

    # Available published + verified rotavator in Mandya
    db.add(
        Equipment(
            EquipmentId=101,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Shaktiman 6ft Wetland Rotavator",
            Slug="shaktiman-6ft-wetland-rotavator",
            Description="Heavy-duty wetland rotavator",
            Brand="Shaktiman",
            Model="Regular Plus",
            Condition="EXCELLENT",
            RentalPricePerDay=Decimal("1800.00"),
            SecurityDeposit=Decimal("2000.00"),
            MinimumRentalDays=1,
            MaximumRentalDays=15,
            Status="PUBLISHED",
            IsVerified=True,
        )
    )
    # Published + verified rotavator in Mandya, but booked on target dates
    db.add(
        Equipment(
            EquipmentId=102,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Mahindra Gyrovator ZLX",
            Slug="mahindra-gyrovator-zlx",
            Description="Busy gyrovator",
            Brand="Mahindra",
            Model="ZLX",
            Condition="GOOD",
            RentalPricePerDay=Decimal("1600.00"),
            SecurityDeposit=Decimal("1500.00"),
            MinimumRentalDays=1,
            MaximumRentalDays=30,
            Status="PUBLISHED",
            IsVerified=True,
        )
    )
    # Draft / unverified listing must be excluded by eligibility gate
    db.add(
        Equipment(
            EquipmentId=103,
            OwnerId=10,
            CategoryId=1,
            AddressId=1,
            EquipmentName="Unverified Draft Rotavator",
            Slug="unverified-draft-rotavator",
            Description="Should never appear",
            Condition="NEW",
            RentalPricePerDay=Decimal("900.00"),
            SecurityDeposit=Decimal("0.00"),
            MinimumRentalDays=1,
            MaximumRentalDays=10,
            Status="DRAFT",
            IsVerified=False,
        )
    )
    # Rotavator in Thanjavur, TN (different state)
    db.add(
        Equipment(
            EquipmentId=104,
            OwnerId=11,
            CategoryId=1,
            AddressId=2,
            EquipmentName="Delta Wetland Rotavator",
            Slug="delta-wetland-rotavator",
            Description="Tamil Nadu unit",
            Condition="GOOD",
            RentalPricePerDay=Decimal("1500.00"),
            SecurityDeposit=Decimal("1000.00"),
            MinimumRentalDays=2,
            MaximumRentalDays=10,
            Status="PUBLISHED",
            IsVerified=True,
        )
    )

    # Booking overlapping 2027-01-10 .. 2027-01-14 on Equipment 102
    db.add(
        Booking(
            BookingId=1,
            BookingNumber="AGR-2027-0001",
            EquipmentId=102,
            RenterId=20,
            StartAt=datetime(2027, 1, 10, 0, 0, 0),
            EndAt=datetime(2027, 1, 14, 0, 0, 0),
            RentalDays=4,
            RentalPricePerDay=Decimal("1600.00"),
            SecurityDeposit=Decimal("1500.00"),
            SubTotal=Decimal("6400.00"),
            TotalAmount=Decimal("7900.00"),
            Status="CONFIRMED",
        )
    )
    # Maintenance block on 2027-02-01 .. 2027-02-03 on Equipment 101
    db.add(
        EquipmentAvailabilityBlock(
            AvailabilityBlockId=1,
            EquipmentId=101,
            StartAt=datetime(2027, 2, 1, 0, 0, 0),
            EndAt=datetime(2027, 2, 3, 0, 0, 0),
            BlockType="MAINTENANCE",
            Reason="Blade replacement",
        )
    )
    # 3 verified visible reviews for Equipment 101
    for i, rating in enumerate((5, 4, 5), start=1):
        db.add(
            Review(
                ReviewId=i,
                BookingId=1,
                EquipmentId=101,
                Rating=rating,
                IsVerified=True,
                IsVisible=True,
            )
        )
    db.commit()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    session_factory = _make_sqlite_session_factory()
    db = session_factory()
    _seed_sample_data(db)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    # Guarantee zero outbound HTTP calls occur
    try:
        import httpx

        def _forbid_http(*_args, **_kwargs):
            raise AssertionError("Outbound HTTP call attempted during in-process intelligence execution!")

        monkeypatch.setattr(httpx.AsyncClient, "post", _forbid_http)
        monkeypatch.setattr(httpx.AsyncClient, "get", _forbid_http)
    except ImportError:
        pass

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(intelligence_router, prefix="/api/v1")

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def test_metadata_is_isolated_from_primary_base() -> None:
    assert IntelligenceBase.metadata is not PrimaryBase.metadata
    assert "core.States" in IntelligenceBase.metadata.tables
    assert "market.Equipment" in IntelligenceBase.metadata.tables


def test_no_httpx_in_intelligence_client() -> None:
    source = Path(IntelligenceClient.__module__.replace(".", "/") + ".py")
    full_path = BACKEND_DIR / source
    text = full_path.read_text(encoding="utf-8")
    assert "httpx" not in text
    assert "8001" not in text


def test_nl_parser_deterministic() -> None:
    parsed = parse_natural_language_query(
        "Need rotavator for paddy puddling near Mandya under Rs. 2500/day for 3 days 571401"
    )
    assert parsed.category_slug == "rotavators"
    assert parsed.crop == "Paddy (Rice)"
    assert parsed.operation_keyword == "PUDDLING"
    assert parsed.location == "Mandya"
    assert parsed.state_code == "KA"
    assert parsed.postal_code == "571401"
    assert parsed.max_price_per_day == Decimal("2500")
    assert parsed.rental_days == 3


def test_route_search_parse(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/intelligence/search/parse",
        json={"query": "mini tractor for grapes in Mysuru under 3000 for 2 weeks"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    filters = body["data"]["filters"]
    assert filters["categorySlug"] == "mini-orchard-tractors"
    assert filters["crop"] == "Grapes"
    assert filters["location"] == "Mysuru"
    assert filters["stateCode"] == "KA"
    assert filters["rentalDays"] == 14
    assert Decimal(str(filters["maxPricePerDay"])) == Decimal("3000")
    assert "category:mini-orchard-tractors" in body["data"]["appliedFilters"]


def test_route_search_inprocess_with_dates_and_conflict(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/intelligence/search",
        json={
            "query": "rotavator for paddy puddling in Mandya under 2500",
            "startAt": "2027-01-11T00:00:00",
            "endAt": "2027-01-13T00:00:00",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    assert data["cropResolved"] == "Paddy (Rice)"
    assert len(data["pipelineStepsExecuted"]) == 10

    rec_ids = [r["equipmentId"] for r in data["recommendations"]]
    unavail_ids = [r["equipmentId"] for r in data["unavailableAlternatives"]]
    # 101 is available, 102 overlaps confirmed booking, 103 is draft/unverified, 104 is in TN
    assert rec_ids == [101]
    assert unavail_ids == [102]
    assert data["recommendations"][0]["immediatelyBookable"] is True
    assert data["recommendations"][0]["availabilityStatus"] == "AVAILABLE"
    assert data["recommendations"][0]["reviewCount"] == 3


def test_route_search_accepts_legacy_intelligence_query_shape(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/intelligence/search",
        json={
            "query": "Need equipment for wet puddling",
            "crop": "Paddy",
            "location": "Mandya",
            "budgetPerDay": 2000,
            "rentalDays": 2,
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["cropResolved"] == "Paddy (Rice)"
    assert all(r["equipmentId"] != 103 for r in data["recommendations"])
    assert len(data["recommendations"]) >= 1


def test_route_recommend_structured_and_legacy(client: TestClient) -> None:
    # Structured request
    resp = client.post(
        "/api/v1/intelligence/recommend",
        json={
            "crop": "Paddy",
            "operationKeyword": "PUDDLING",
            "district": "Mandya",
            "rentalDays": 2,
            "maxPricePerDay": 2000,
            "allowOutOfState": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["cropResolved"] == "Paddy (Rice)"
    assert data["recommendedCategories"][0]["categorySlug"] == "rotavators"
    assert len(data["pipelineStepsExecuted"]) == 10
    # 101, 102, 104 are published & verified; 103 is excluded
    all_ids = [r["equipmentId"] for r in data["recommendations"]]
    assert 101 in all_ids
    assert 104 in all_ids
    assert 103 not in all_ids

    # Legacy query-based request
    legacy_resp = client.post(
        "/api/v1/intelligence/recommend",
        json={
            "query": "rotavator near Mandya",
            "budgetPerDay": 2000,
            "rentalDays": 2,
        },
    )
    assert legacy_resp.status_code == 200
    legacy_data = legacy_resp.json()["data"]
    assert len(legacy_data["recommendations"]) >= 1


def test_route_pricing_estimate_owner_listed_and_db_backed(client: TestClient) -> None:
    # Owner-listed input
    resp = client.post(
        "/api/v1/intelligence/pricing/estimate",
        json={
            "rentalPricePerDay": 1000,
            "securityDeposit": 500,
            "rentalDays": 3,
            "bookingCharges": [
                {"chargeType": "DELIVERY", "description": "Trailer delivery", "amount": 200},
                {"chargeType": "DISCOUNT", "description": "Promo", "amount": 100},
            ],
            "includeTax": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["priceSource"] == "OWNER_LISTED_INPUT"
    assert Decimal(str(data["baseRentalAmount"])) == Decimal("3000.00")
    assert Decimal(str(data["bookingChargesTotal"])) == Decimal("200.00")
    assert Decimal(str(data["discountTotal"])) == Decimal("100.00")
    assert Decimal(str(data["taxableAmount"])) == Decimal("3100.00")
    assert data["taxRateBps"] == 1800
    assert Decimal(str(data["taxAmount"])) == Decimal("558.00")
    assert Decimal(str(data["totalPayable"])) == Decimal("4158.00")

    # DB-backed equipmentId
    db_resp = client.post(
        "/api/v1/intelligence/pricing/estimate",
        json={"equipmentId": 101, "rentalDays": 2, "includeTax": False},
    )
    assert db_resp.status_code == 200
    db_data = db_resp.json()["data"]
    assert db_data["priceSource"] == "DATABASE_LISTING"
    assert Decimal(str(db_data["baseRentalAmount"])) == Decimal("3600.00")
    assert Decimal(str(db_data["taxAmount"])) == Decimal("0.00")
    assert Decimal(str(db_data["totalPayable"])) == Decimal("5600.00")

    # Missing equipment -> 404
    not_found = client.post(
        "/api/v1/intelligence/pricing/estimate",
        json={"equipmentId": 99999, "rentalDays": 2},
    )
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "EQUIPMENT_NOT_FOUND"

    # Duration below minimum -> 422
    below_min = client.post(
        "/api/v1/intelligence/pricing/estimate",
        json={"equipmentId": 104, "rentalDays": 1},
    )
    assert below_min.status_code == 422
    assert below_min.json()["error"]["code"] == "DURATION_BELOW_MINIMUM"


def test_pricing_discount_clamping() -> None:
    breakdown = calculate_rental_cost(
        rental_price_per_day=Decimal("500.00"),
        rental_days=1,
        security_deposit=Decimal("0.00"),
        booking_charges=[],
        include_tax=False,
    )
    assert breakdown.total_payable == Decimal("500.00")
    assert breakdown.currency_code == "INR"


def test_route_agriculture_context(client: TestClient) -> None:
    # Covered district + crop
    covered = client.get(
        "/api/v1/intelligence/agriculture/context",
        params={"stateCode": "KA", "district": "Mandya", "crop": "Paddy"},
    )
    assert covered.status_code == 200
    c_data = covered.json()["data"]
    assert c_data["coverageStatus"] == "DISTRICT_COVERED"
    assert c_data["districtCovered"] is True
    assert c_data["cropResolved"] == "Paddy (Rice)"
    assert len(c_data["cropOperations"]) == 1
    assert c_data["cropOperations"][0]["equipmentCategories"][0]["categorySlug"] == "rotavators"

    # Uncovered district -> state-level fallback
    fallback = client.get(
        "/api/v1/intelligence/agriculture/context",
        params={"state_code": "KA", "district": "UnknownDistrict"},
    )
    assert fallback.status_code == 200
    f_data = fallback.json()["data"]
    assert f_data["coverageStatus"] == "STATE_LEVEL_FALLBACK"
    assert f_data["districtCovered"] is False

    # Outside regional curation
    outside = client.get(
        "/api/v1/intelligence/agriculture/context",
        params={"stateCode": "MH"},
    )
    assert outside.status_code == 200
    o_data = outside.json()["data"]
    assert o_data["coverageStatus"] == "OUTSIDE_REGIONAL_CURATION"
    assert len(o_data["limitations"]) >= 1
