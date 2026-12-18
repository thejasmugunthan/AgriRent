from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timedelta
from decimal import Decimal
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.dependencies.db import get_db
from app.main import app
from app.models.auth import User
from app.models.booking import Booking
from app.models.core import Address, District
from app.models.engagement import Review
from app.models.market import (
    Equipment,
    EquipmentAvailabilityBlock,
    EquipmentCategory,
    EquipmentImage,
)


@pytest.fixture()
def db_rollback_client() -> Generator[tuple[TestClient, Session], None, None]:
    """Provide a TestClient backed by a rolled-back SQL Server transaction."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, expire_on_commit=False)

    def _override_get_db() -> Generator[Session, None, None]:
        yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client, session
    finally:
        app.dependency_overrides.pop(get_db, None)
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def _seed_marketplace_fixtures(session: Session) -> dict[str, int]:
    """Insert ephemeral marketplace test rows inside the caller's rolled-back transaction."""
    uid = uuid.uuid4().hex[:8]
    district = session.scalars(select(District).order_by(District.district_id.asc())).first()
    assert district is not None

    categories = list(
        session.scalars(
            select(EquipmentCategory)
            .where(EquipmentCategory.is_active == True)  # noqa: E712
            .order_by(EquipmentCategory.category_id.asc())
        ).all()
    )
    assert len(categories) >= 2
    cat_primary = categories[0]
    cat_secondary = categories[1]

    owner = User(
        first_name="Ravi",
        last_name="Kumar",
        email=f"owner.{uid}@example.com",
        normalized_email=f"OWNER.{uid.upper()}@EXAMPLE.COM",
        password_hash="test-hash-not-used",
        is_email_verified=True,
        email_verified_at=datetime(2026, 12, 1, 10, 0, 0),
        is_active=True,
    )
    renter = User(
        first_name="Anitha",
        last_name="Devi",
        email=f"renter.{uid}@example.com",
        normalized_email=f"RENTER.{uid.upper()}@EXAMPLE.COM",
        password_hash="test-hash-not-used",
        is_email_verified=True,
        email_verified_at=datetime(2026, 12, 1, 10, 0, 0),
        is_active=True,
    )
    session.add_all([owner, renter])
    session.flush()

    address = Address(
        user_id=owner.user_id,
        address_type="BUSINESS",
        address_line1="12 Farm Road",
        village="Pollachi",
        locality="Kinathukadavu",
        district_id=district.district_id,
        postal_code="642001",
    )
    session.add(address)
    session.flush()

    eq_available = Equipment(
        owner_id=owner.user_id,
        category_id=cat_primary.category_id,
        address_id=address.address_id,
        equipment_name=f"Mahindra 575 DI {uid}",
        slug=f"mahindra-575-di-{uid}",
        description="45 HP tractor ideal for paddy field preparation.",
        brand="Mahindra",
        model="575 DI",
        manufacturing_year=2024,
        condition="EXCELLENT",
        rental_price_per_day=Decimal("1800.00"),
        security_deposit=Decimal("5000.00"),
        minimum_rental_days=1,
        maximum_rental_days=30,
        status="PUBLISHED",
        is_verified=True,
        published_at=datetime(2026, 12, 1, 10, 0, 0),
    )
    eq_blocked = Equipment(
        owner_id=owner.user_id,
        category_id=cat_secondary.category_id,
        address_id=address.address_id,
        equipment_name=f"John Deere Harvester {uid}",
        slug=f"john-deere-harvester-{uid}",
        description="Combine harvester for grain crops.",
        brand="John Deere",
        model="W70",
        manufacturing_year=2023,
        condition="GOOD",
        rental_price_per_day=Decimal("4200.00"),
        security_deposit=Decimal("10000.00"),
        minimum_rental_days=1,
        status="PUBLISHED",
        is_verified=True,
        published_at=datetime(2026, 12, 2, 10, 0, 0),
    )
    eq_booked = Equipment(
        owner_id=owner.user_id,
        category_id=cat_primary.category_id,
        address_id=address.address_id,
        equipment_name=f"Kubota Tractor {uid}",
        slug=f"kubota-tractor-{uid}",
        description="Compact tractor for orchard and paddy work.",
        brand="Kubota",
        model="MU4501",
        condition="NEW",
        rental_price_per_day=Decimal("2100.00"),
        security_deposit=Decimal("5000.00"),
        minimum_rental_days=1,
        status="PUBLISHED",
        is_verified=False,
        published_at=datetime(2026, 12, 3, 10, 0, 0),
    )
    eq_draft = Equipment(
        owner_id=owner.user_id,
        category_id=cat_primary.category_id,
        address_id=address.address_id,
        equipment_name=f"Draft Rotavator {uid}",
        slug=f"draft-rotavator-{uid}",
        description="Unpublished draft equipment.",
        condition="GOOD",
        rental_price_per_day=Decimal("900.00"),
        security_deposit=Decimal("1500.00"),
        minimum_rental_days=1,
        status="DRAFT",
        is_verified=False,
    )
    session.add_all([eq_available, eq_blocked, eq_booked, eq_draft])
    session.flush()

    session.add(
        EquipmentImage(
            equipment_id=eq_available.equipment_id,
            image_url="https://example.com/mahindra-primary.jpg",
            storage_key=f"test/{uid}/primary.jpg",
            alt_text="Mahindra tractor",
            display_order=0,
            is_primary=True,
        )
    )

    session.add(
        EquipmentAvailabilityBlock(
            equipment_id=eq_blocked.equipment_id,
            start_at=datetime(2026, 12, 20, 0, 0, 0),
            end_at=datetime(2026, 12, 24, 23, 59, 59),
            block_type="MAINTENANCE",
            reason="Scheduled servicing",
            created_by=owner.user_id,
        )
    )

    confirmed_booking = Booking(
        booking_number=f"BK-{uid}-1",
        equipment_id=eq_booked.equipment_id,
        renter_id=renter.user_id,
        start_at=datetime(2026, 12, 21, 0, 0, 0),
        end_at=datetime(2026, 12, 23, 23, 59, 59),
        rental_days=3,
        rental_price_per_day=Decimal("2100.00"),
        security_deposit=Decimal("5000.00"),
        sub_total=Decimal("6300.00"),
        total_amount=Decimal("11300.00"),
        status="CONFIRMED",
    )
    completed_booking = Booking(
        booking_number=f"BK-{uid}-2",
        equipment_id=eq_available.equipment_id,
        renter_id=renter.user_id,
        start_at=datetime(2026, 11, 10, 0, 0, 0),
        end_at=datetime(2026, 11, 12, 23, 59, 59),
        rental_days=3,
        rental_price_per_day=Decimal("1800.00"),
        security_deposit=Decimal("5000.00"),
        sub_total=Decimal("5400.00"),
        total_amount=Decimal("10400.00"),
        status="COMPLETED",
    )
    session.add_all([confirmed_booking, completed_booking])
    session.flush()

    visible_review = Review(
        booking_id=completed_booking.booking_id,
        reviewer_id=renter.user_id,
        reviewee_id=owner.user_id,
        equipment_id=eq_available.equipment_id,
        rating=5,
        review_title="Reliable tractor",
        review_comment="Delivered on time and ran smoothly.",
        is_verified=True,
        is_visible=True,
    )
    hidden_review = Review(
        booking_id=confirmed_booking.booking_id,
        reviewer_id=renter.user_id,
        reviewee_id=owner.user_id,
        equipment_id=eq_booked.equipment_id,
        rating=1,
        review_title="Hidden moderation review",
        review_comment="Should not appear publicly.",
        is_verified=False,
        is_visible=False,
    )
    session.add_all([visible_review, hidden_review])
    session.flush()

    return {
        "uid": uid,
        "district_name": district.district_name,
        "cat_primary_id": cat_primary.category_id,
        "cat_primary_slug": cat_primary.category_slug,
        "cat_primary_name": cat_primary.category_name,
        "eq_available_id": eq_available.equipment_id,
        "eq_blocked_id": eq_blocked.equipment_id,
        "eq_booked_id": eq_booked.equipment_id,
        "eq_draft_id": eq_draft.equipment_id,
    }


def test_list_categories_live_seed(client: TestClient) -> None:
    resp = client.get("/api/v1/categories")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    items = body["data"]["items"]
    assert len(items) == 17
    ids = [item["CategoryId"] for item in items]
    assert ids == sorted(ids)
    assert all("equipmentCount" in item and isinstance(item["equipmentCount"], int) for item in items)
    assert "requestId" in body["meta"]


def test_categories_count_published_equipment_only(
    db_rollback_client: tuple[TestClient, Session],
) -> None:
    test_client, session = db_rollback_client
    fx = _seed_marketplace_fixtures(session)

    resp = test_client.get("/api/v1/categories")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    primary = next(i for i in items if i["CategoryId"] == fx["cat_primary_id"])
    # eq_available + eq_booked are PUBLISHED; eq_draft is DRAFT and excluded
    assert primary["equipmentCount"] >= 2


def test_equipment_filters_pagination_and_availability(
    db_rollback_client: tuple[TestClient, Session],
) -> None:
    test_client, session = db_rollback_client
    fx = _seed_marketplace_fixtures(session)
    uid = fx["uid"]

    # Search by q and verify DRAFT is excluded
    resp = test_client.get("/api/v1/equipment", params={"q": uid})
    assert resp.status_code == 200
    data = resp.json()["data"]
    returned_ids = {item["EquipmentId"] for item in data["items"]}
    assert returned_ids == {fx["eq_available_id"], fx["eq_blocked_id"], fx["eq_booked_id"]}
    assert fx["eq_draft_id"] not in returned_ids
    assert data["pagination"]["totalItems"] == 3

    # Filter by category slug
    resp_cat = test_client.get(
        "/api/v1/equipment",
        params={"q": uid, "category": fx["cat_primary_slug"]},
    )
    assert resp_cat.status_code == 200
    cat_ids = {item["EquipmentId"] for item in resp_cat.json()["data"]["items"]}
    assert cat_ids == {fx["eq_available_id"], fx["eq_booked_id"]}

    # Filter by location (locality / postal code / district)
    resp_loc = test_client.get(
        "/api/v1/equipment",
        params={"q": uid, "location": "Kinathukadavu"},
    )
    assert resp_loc.status_code == 200
    assert len(resp_loc.json()["data"]["items"]) == 3

    resp_pin = test_client.get(
        "/api/v1/equipment",
        params={"q": uid, "location": "642001"},
    )
    assert resp_pin.status_code == 200
    assert len(resp_pin.json()["data"]["items"]) == 3

    # Availability exclusion: 2026-12-21..2026-12-22 overlaps both eq_blocked and eq_booked
    resp_avail = test_client.get(
        "/api/v1/equipment",
        params={"q": uid, "startDate": "2026-12-21", "endDate": "2026-12-22"},
    )
    assert resp_avail.status_code == 200
    avail_ids = {item["EquipmentId"] for item in resp_avail.json()["data"]["items"]}
    assert avail_ids == {fx["eq_available_id"]}

    # Non-overlapping dates include all 3 published items
    resp_open = test_client.get(
        "/api/v1/equipment",
        params={"q": uid, "startDate": "2027-01-05", "endDate": "2027-01-08"},
    )
    assert resp_open.status_code == 200
    open_ids = {item["EquipmentId"] for item in resp_open.json()["data"]["items"]}
    assert open_ids == {fx["eq_available_id"], fx["eq_blocked_id"], fx["eq_booked_id"]}

    # Pagination
    resp_page = test_client.get(
        "/api/v1/equipment",
        params={"q": uid, "page": 1, "pageSize": 2},
    )
    assert resp_page.status_code == 200
    page_data = resp_page.json()["data"]
    assert len(page_data["items"]) == 2
    assert page_data["pagination"]["totalPages"] == 2
    assert page_data["pagination"]["hasNextPage"] is True
    assert page_data["pagination"]["hasPrevPage"] is False


def test_equipment_invalid_date_range_returns_422(client: TestClient) -> None:
    resp = client.get(
        "/api/v1/equipment",
        params={"startDate": "2026-12-25", "endDate": "2026-12-20"},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_equipment_detail_and_404(
    db_rollback_client: tuple[TestClient, Session],
) -> None:
    test_client, session = db_rollback_client
    fx = _seed_marketplace_fixtures(session)

    resp = test_client.get(f"/api/v1/equipment/{fx['eq_available_id']}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert detail["EquipmentId"] == fx["eq_available_id"]
    assert detail["ImageUrl"] == "https://example.com/mahindra-primary.jpg"
    assert len(detail["Images"]) == 1
    assert detail["AverageRating"] == 5.0
    assert detail["ReviewCount"] == 1
    assert detail["IsAvailable"] is True

    # Draft equipment is not exposed publicly
    resp_draft = test_client.get(f"/api/v1/equipment/{fx['eq_draft_id']}")
    assert resp_draft.status_code == 404
    assert resp_draft.json()["error"]["code"] == "EQUIPMENT_NOT_FOUND"

    # Missing ID returns 404
    resp_missing = test_client.get("/api/v1/equipment/999999999")
    assert resp_missing.status_code == 404
    assert resp_missing.json()["error"]["code"] == "EQUIPMENT_NOT_FOUND"


def test_featured_reviews_empty_and_visible(
    client: TestClient,
    db_rollback_client: tuple[TestClient, Session],
) -> None:
    # Empty state against live DB
    empty_resp = client.get("/api/v1/reviews/featured")
    assert empty_resp.status_code == 200
    assert empty_resp.json()["success"] is True
    assert isinstance(empty_resp.json()["data"]["items"], list)

    # Seeded visible vs hidden review
    test_client, session = db_rollback_client
    fx = _seed_marketplace_fixtures(session)
    resp = test_client.get("/api/v1/reviews/featured")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert any(
        item["title"] == "Reliable tractor"
        and item["reviewerName"] == "Anitha Devi"
        and fx["uid"] in item["equipmentName"]
        for item in items
    )
    assert all(item["title"] != "Hidden moderation review" for item in items)


def test_agriculture_crops_and_operations_live_seed(client: TestClient) -> None:
    crops_resp = client.get("/api/v1/agriculture/crops")
    assert crops_resp.status_code == 200
    crops_body = crops_resp.json()
    assert crops_body["success"] is True
    crops = crops_body["data"]["items"]
    assert len(crops) == 17
    first_crop = crops[0]
    assert {"CropId", "CropName", "ScientificName", "CropType", "Description"} <= set(
        first_crop.keys()
    )

    ops_resp = client.get(f"/api/v1/agriculture/crops/{first_crop['CropId']}/operations")
    assert ops_resp.status_code == 200
    ops_data = ops_resp.json()["data"]
    assert ops_data["crop"]["CropId"] == first_crop["CropId"]
    operations = ops_data["items"]
    assert len(operations) > 0
    seq_orders = [op["SequenceOrder"] for op in operations]
    assert seq_orders == sorted(seq_orders)
    assert any(len(op["equipmentCategories"]) > 0 for op in operations)

    missing_resp = client.get("/api/v1/agriculture/crops/99999999/operations")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "CROP_NOT_FOUND"


def test_intelligence_validation_errors(client: TestClient) -> None:
    for path in ("/api/v1/intelligence/search", "/api/v1/intelligence/recommend"):
        short_resp = client.post(path, json={"query": "hi"})
        assert short_resp.status_code == 422
        assert short_resp.json()["error"]["code"] == "VALIDATION_ERROR"

        extra_resp = client.post(path, json={"query": "tractor near coimbatore", "unknown": 1})
        assert extra_resp.status_code == 422
        assert extra_resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_intelligence_forwards_mocked_responses(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[tuple[str, dict[str, object]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured.append((request.url.path, json.loads(request.content.decode("utf-8"))))
        if request.url.path == "/api/v1/search":
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "interpretedQuery": {"crop": "Paddy", "location": "Coimbatore"},
                        "recommendations": [
                            {
                                "equipmentId": "1",
                                "equipmentName": "Mahindra 575 DI",
                                "categoryName": "Tractors",
                                "operationName": "Land Preparation",
                                "locationLabel": "Coimbatore, Tamil Nadu",
                                "availabilityStatus": "AVAILABLE",
                                "isBookable": True,
                                "rentalPricePerDay": 1800,
                                "reason": "Matches paddy land preparation within budget.",
                            }
                        ],
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "recommendations": [
                    {
                        "equipmentId": "2",
                        "equipmentName": "Rotavator 6ft",
                        "categoryName": "Tillage",
                        "operationName": "Secondary Tillage",
                        "locationLabel": "Coimbatore, Tamil Nadu",
                        "availabilityStatus": "AVAILABLE",
                        "isBookable": True,
                        "rentalPricePerDay": 1200,
                        "reason": "Recommended for paddy puddling.",
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def mock_async_client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", mock_async_client)

    search_resp = client.post(
        "/api/v1/intelligence/search",
        json={
            "query": "Find a tractor near Coimbatore",
            "location": "Coimbatore",
            "crop": "Paddy",
            "budget_per_day": 2000,
            "rental_days": 3,
        },
    )
    assert search_resp.status_code == 200
    search_body = search_resp.json()
    assert search_body["success"] is True
    assert search_body["data"]["interpretedQuery"]["crop"] == "Paddy"
    assert len(search_body["data"]["recommendations"]) == 1

    rec_resp = client.post(
        "/api/v1/intelligence/recommend",
        json={"query": "Prepare paddy field for sowing", "crop": "Paddy"},
    )
    assert rec_resp.status_code == 200
    rec_body = rec_resp.json()
    assert rec_body["success"] is True
    assert rec_body["data"]["recommendations"][0]["equipmentName"] == "Rotavator 6ft"

    assert [path for path, _ in captured] == ["/api/v1/search", "/api/v1/recommend"]


def test_intelligence_unavailable_returns_503(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    transport = httpx.MockTransport(failing_handler)
    real_async_client = httpx.AsyncClient

    def mock_async_client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", mock_async_client)

    for path in ("/api/v1/intelligence/search", "/api/v1/intelligence/recommend"):
        resp = client.post(path, json={"query": "Need tractor for ploughing"})
        assert resp.status_code == 503
        body = resp.json()
        assert body["success"] is False
        assert body["error"]["code"] == "INTELLIGENCE_UNAVAILABLE"
