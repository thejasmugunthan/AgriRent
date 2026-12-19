from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import District
from app.models.market import EquipmentCategory


def _register_and_auth(
    test_client: TestClient,
    *,
    role: str,
    prefix: str,
) -> tuple[int, dict[str, str]]:
    uid = uuid.uuid4().hex[:8]
    resp = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": prefix.capitalize(),
            "lastName": "User",
            "email": f"{prefix}.{uid}@example.com",
            "password": "StrongPassword!1",
            "role": role,
        },
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    return int(data["user"]["userId"]), {"Authorization": f"Bearer {data['accessToken']}"}


def test_owner_equipment_crud_rowversion_images_and_availability(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    owner_id, owner_headers = _register_and_auth(test_client, role="EquipmentOwner", prefix="eqowner")
    _, farmer_headers = _register_and_auth(test_client, role="Farmer", prefix="eqfarmer")

    district = session.scalars(select(District).order_by(District.district_id.asc())).first()
    category = session.scalars(
        select(EquipmentCategory)
        .where(EquipmentCategory.is_active == True)  # noqa: E712
        .order_by(EquipmentCategory.category_id.asc())
    ).first()
    assert district is not None and category is not None

    # Farmer cannot create or list owner equipment
    forbidden_create = test_client.post(
        "/api/v1/equipment",
        headers=farmer_headers,
        json={
            "categoryId": category.category_id,
            "equipmentName": "Forbidden Tractor",
            "description": "Should be rejected for farmer role.",
            "rentalPricePerDay": "1500.00",
            "districtId": district.district_id,
            "addressLine1": "1 Field Way",
            "postalCode": "641001",
        },
    )
    assert forbidden_create.status_code == 403
    assert forbidden_create.json()["error"]["code"] == "FORBIDDEN"

    # Owner creates equipment with inline address fields
    uid = uuid.uuid4().hex[:6]
    create_resp = test_client.post(
        "/api/v1/equipment",
        headers=owner_headers,
        json={
            "categoryId": category.category_id,
            "equipmentName": f"Swaraj 744 FE {uid}",
            "description": "48 HP tractor suitable for ploughing and haulage.",
            "brand": "Swaraj",
            "model": "744 FE",
            "manufacturingYear": 2024,
            "condition": "EXCELLENT",
            "rentalPricePerDay": "1650.00",
            "securityDeposit": "4000.00",
            "minimumRentalDays": 1,
            "maximumRentalDays": 15,
            "districtId": district.district_id,
            "addressLine1": "44 Avinashi Road",
            "locality": "Neelambur",
            "postalCode": "641062",
        },
    )
    assert create_resp.status_code == 201
    eq = create_resp.json()["data"]
    eq_id = eq["EquipmentId"]
    rv_1 = eq["RowVersion"]
    assert eq["OwnerId"] == owner_id
    assert eq["Status"] == "PUBLISHED"
    assert rv_1 is not None

    # Owner equipment listing includes created item
    owner_list = test_client.get("/api/v1/equipment/owner/me", headers=owner_headers)
    assert owner_list.status_code == 200
    assert any(item["EquipmentId"] == eq_id for item in owner_list.json()["data"]["items"])

    # Update with matching RowVersion succeeds; stale RowVersion returns 409 CONCURRENCY_CONFLICT
    patch_ok = test_client.patch(
        f"/api/v1/equipment/{eq_id}",
        headers=owner_headers,
        json={"rentalPricePerDay": "1750.00", "rowVersion": rv_1},
    )
    assert patch_ok.status_code == 200
    assert patch_ok.json()["data"]["RentalPricePerDay"] == 1750.0
    rv_2 = patch_ok.json()["data"]["RowVersion"]
    assert rv_2 != rv_1

    patch_stale = test_client.patch(
        f"/api/v1/equipment/{eq_id}",
        headers=owner_headers,
        json={"rentalPricePerDay": "1900.00", "rowVersion": rv_1},
    )
    assert patch_stale.status_code == 409
    assert patch_stale.json()["error"]["code"] == "CONCURRENCY_CONFLICT"

    # Attach image
    img_resp = test_client.post(
        f"/api/v1/equipment/{eq_id}/images",
        headers=owner_headers,
        json={
            "imageUrl": f"/api/v1/uploads/test-{uid}.png",
            "storageKey": f"uploads/test-{uid}.png",
            "altText": "Swaraj front view",
            "isPrimary": True,
        },
    )
    assert img_resp.status_code == 201
    assert img_resp.json()["data"]["IsPrimary"] is True

    # Availability block create, list, delete
    block_resp = test_client.post(
        f"/api/v1/availability/equipment/{eq_id}",
        headers=owner_headers,
        json={
            "startAt": "2027-02-10T00:00:00Z",
            "endAt": "2027-02-12T23:59:59Z",
            "blockType": "MAINTENANCE",
            "reason": "Engine oil change",
        },
    )
    assert block_resp.status_code == 201
    block_id = block_resp.json()["data"]["AvailabilityBlockId"]

    avail_get = test_client.get(f"/api/v1/availability/equipment/{eq_id}")
    assert avail_get.status_code == 200
    assert len(avail_get.json()["data"]["blocks"]) == 1

    block_del = test_client.delete(
        f"/api/v1/availability/equipment/{eq_id}/{block_id}",
        headers=owner_headers,
    )
    assert block_del.status_code == 200
    assert block_del.json()["data"]["deleted"] is True

    # Archive equipment succeeds when no active bookings exist
    arch_resp = test_client.delete(f"/api/v1/equipment/{eq_id}", headers=owner_headers)
    assert arch_resp.status_code == 200
    assert arch_resp.json()["data"]["Status"] == "ARCHIVED"


def test_booking_lifecycle_conflicts_analytics_and_verified_reviews(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    owner_id, owner_headers = _register_and_auth(test_client, role="EquipmentOwner", prefix="bkowner")
    renter_id, renter_headers = _register_and_auth(test_client, role="Farmer", prefix="bkfarmer")
    _, bystander_headers = _register_and_auth(test_client, role="Farmer", prefix="bystander")

    district = session.scalars(select(District).order_by(District.district_id.asc())).first()
    category = session.scalars(
        select(EquipmentCategory)
        .where(EquipmentCategory.is_active == True)  # noqa: E712
        .order_by(EquipmentCategory.category_id.asc())
    ).first()
    assert district is not None and category is not None

    eq_resp = test_client.post(
        "/api/v1/equipment",
        headers=owner_headers,
        json={
            "categoryId": category.category_id,
            "equipmentName": f"John Deere 5310 {uuid.uuid4().hex[:6]}",
            "description": "55 HP heavy duty tractor.",
            "rentalPricePerDay": "2000.00",
            "securityDeposit": "3000.00",
            "districtId": district.district_id,
            "addressLine1": "88 Pollachi Main Rd",
            "postalCode": "642001",
        },
    )
    assert eq_resp.status_code == 201
    eq_id = eq_resp.json()["data"]["EquipmentId"]

    # Maintenance block on Mar 20-22
    blk = test_client.post(
        f"/api/v1/availability/equipment/{eq_id}",
        headers=owner_headers,
        json={
            "startAt": "2027-03-20T00:00:00Z",
            "endAt": "2027-03-22T00:00:00Z",
            "blockType": "MAINTENANCE",
        },
    )
    assert blk.status_code == 201

    # Owner cannot self-book
    self_book = test_client.post(
        "/api/v1/bookings",
        headers=owner_headers,
        json={
            "equipmentId": eq_id,
            "startAt": "2027-03-10T00:00:00Z",
            "endAt": "2027-03-12T00:00:00Z",
        },
    )
    assert self_book.status_code == 400
    assert self_book.json()["error"]["code"] == "SELF_BOOKING_NOT_ALLOWED"

    # Booking overlapping maintenance block returns 409 AVAILABILITY_CONFLICT
    blocked_book = test_client.post(
        "/api/v1/bookings",
        headers=renter_headers,
        json={
            "equipmentId": eq_id,
            "startAt": "2027-03-21T00:00:00Z",
            "endAt": "2027-03-23T00:00:00Z",
        },
    )
    assert blocked_book.status_code == 409
    assert blocked_book.json()["error"]["code"] == "AVAILABILITY_CONFLICT"

    # Valid booking for Mar 10-13 (3 days)
    bk_resp = test_client.post(
        "/api/v1/bookings",
        headers=renter_headers,
        json={
            "equipmentId": eq_id,
            "startAt": "2027-03-10T00:00:00Z",
            "endAt": "2027-03-13T00:00:00Z",
            "renterNotes": "Need early morning delivery",
        },
    )
    assert bk_resp.status_code == 201
    bk = bk_resp.json()["data"]
    bk_id = bk["BookingId"]
    assert bk["Status"] == "PENDING"
    assert bk["RentalDays"] == 3
    assert bk["SubTotal"] == 6000.0
    assert bk["TotalAmount"] == 9000.0
    assert {c["ChargeType"] for c in bk["Charges"]} == {"RENTAL", "SECURITY_DEPOSIT"}
    assert len(bk["StatusHistory"]) == 1

    # Overlapping second booking returns 409 BOOKING_CONFLICT
    overlap_resp = test_client.post(
        "/api/v1/bookings",
        headers=bystander_headers,
        json={
            "equipmentId": eq_id,
            "startAt": "2027-03-11T00:00:00Z",
            "endAt": "2027-03-14T00:00:00Z",
        },
    )
    assert overlap_resp.status_code == 409
    assert overlap_resp.json()["error"]["code"] == "BOOKING_CONFLICT"

    # Cannot archive equipment while booking is active
    arch_blocked = test_client.delete(f"/api/v1/equipment/{eq_id}", headers=owner_headers)
    assert arch_blocked.status_code == 409
    assert arch_blocked.json()["error"]["code"] == "EQUIPMENT_HAS_ACTIVE_BOOKINGS"

    # Bystander cannot view booking
    forbidden_view = test_client.get(f"/api/v1/bookings/{bk_id}", headers=bystander_headers)
    assert forbidden_view.status_code == 403

    # Renter cannot confirm; only owner can confirm -> start -> complete
    renter_confirm = test_client.post(f"/api/v1/bookings/{bk_id}/confirm", headers=renter_headers)
    assert renter_confirm.status_code == 403

    # Review before completion fails with 409 BOOKING_NOT_COMPLETED
    early_review = test_client.post(
        "/api/v1/reviews",
        headers=renter_headers,
        json={"bookingId": bk_id, "rating": 5, "title": "Too early"},
    )
    assert early_review.status_code == 409
    assert early_review.json()["error"]["code"] == "BOOKING_NOT_COMPLETED"

    # Complete lifecycle transitions
    assert test_client.post(f"/api/v1/bookings/{bk_id}/confirm", headers=owner_headers).json()["data"]["Status"] == "CONFIRMED"
    assert test_client.post(f"/api/v1/bookings/{bk_id}/start", headers=owner_headers).json()["data"]["Status"] == "ONGOING"
    completed = test_client.post(f"/api/v1/bookings/{bk_id}/complete", headers=owner_headers)
    assert completed.status_code == 200
    assert completed.json()["data"]["Status"] == "COMPLETED"
    assert len(completed.json()["data"]["StatusHistory"]) == 4

    # Invalid transition after completion
    bad_cancel = test_client.post(f"/api/v1/bookings/{bk_id}/cancel", headers=renter_headers)
    assert bad_cancel.status_code == 409
    assert bad_cancel.json()["error"]["code"] == "INVALID_STATE_TRANSITION"

    # List bookings by farmer and owner scope
    farmer_list = test_client.get("/api/v1/bookings", params={"scope": "farmer"}, headers=renter_headers)
    owner_list = test_client.get("/api/v1/bookings", params={"scope": "owner"}, headers=owner_headers)
    assert farmer_list.status_code == 200 and farmer_list.json()["data"]["pagination"]["totalItems"] == 1
    assert owner_list.status_code == 200 and owner_list.json()["data"]["pagination"]["totalItems"] == 1

    # Verified review on completed booking + duplicate guard
    rev_ok = test_client.post(
        "/api/v1/reviews",
        headers=renter_headers,
        json={
            "bookingId": bk_id,
            "rating": 5,
            "title": "Powerful tractor",
            "comment": "Completed field work smoothly.",
        },
    )
    assert rev_ok.status_code == 201
    assert rev_ok.json()["data"]["isVerified"] is True
    assert rev_ok.json()["data"]["reviewerId"] == renter_id
    assert rev_ok.json()["data"]["revieweeId"] == owner_id

    rev_dup = test_client.post(
        "/api/v1/reviews",
        headers=renter_headers,
        json={"bookingId": bk_id, "rating": 4, "title": "Duplicate"},
    )
    assert rev_dup.status_code == 409
    assert rev_dup.json()["error"]["code"] == "DUPLICATE_REVIEW"

    # Analytics endpoints
    owner_an = test_client.get("/api/v1/bookings/analytics/owner", headers=owner_headers)
    assert owner_an.status_code == 200
    assert owner_an.json()["data"]["completedBookings"] == 1
    assert owner_an.json()["data"]["totalEarnings"] == 6000.0

    farmer_an = test_client.get("/api/v1/bookings/analytics/farmer", headers=renter_headers)
    assert farmer_an.status_code == 200
    assert farmer_an.json()["data"]["completedBookings"] == 1
    assert farmer_an.json()["data"]["totalSpend"] == 6000.0

    # Renter cancel flow on a new booking
    bk2 = test_client.post(
        "/api/v1/bookings",
        headers=renter_headers,
        json={
            "equipmentId": eq_id,
            "startAt": "2027-04-01T00:00:00Z",
            "endAt": "2027-04-02T00:00:00Z",
        },
    )
    assert bk2.status_code == 201
    bk2_id = bk2.json()["data"]["BookingId"]
    cancel_ok = test_client.post(
        f"/api/v1/bookings/{bk2_id}/cancel",
        headers=renter_headers,
        json={"reason": "Schedule changed"},
    )
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["data"]["Status"] == "CANCELLED"


def test_pricing_estimate_proxy_forwards_and_handles_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/pricing/estimate"
        return httpx.Response(
            200,
            json={
                "success": True,
                "data": {
                    "rentalPricePerDay": "1500.00",
                    "rentalDays": 3,
                    "baseRentalAmount": "4500.00",
                    "taxAmount": "810.00",
                    "totalPayable": "7310.00",
                },
            },
        )

    transport = httpx.MockTransport(ok_handler)
    real_async_client = httpx.AsyncClient

    def mock_async_client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", mock_async_client)

    resp = client.post(
        "/api/v1/intelligence/pricing/estimate",
        json={"rentalPricePerDay": "1500.00", "rentalDays": 3, "securityDeposit": "2000.00"},
    )
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert resp.json()["data"]["totalPayable"] == "7310.00"

    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    fail_transport = httpx.MockTransport(fail_handler)

    def mock_fail_client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        kwargs["transport"] = fail_transport
        return real_async_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", mock_fail_client)
    resp_down = client.post(
        "/api/v1/intelligence/pricing/estimate",
        json={"rentalPricePerDay": "1500.00", "rentalDays": 3},
    )
    assert resp_down.status_code == 503
    assert resp_down.json()["error"]["code"] == "INTELLIGENCE_UNAVAILABLE"
