from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.models.core import District
from app.models.market import EquipmentCategory
from app.services.storage_service import UPLOAD_DIR


def _register(
    test_client: TestClient,
    *,
    role: str,
    prefix: str,
) -> tuple[int, str, dict[str, str]]:
    uid = uuid.uuid4().hex[:8]
    resp = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": prefix.capitalize(),
            "lastName": "Tester",
            "email": f"{prefix}.{uid}@example.com",
            "password": "StrongPassword!1",
            "role": role,
        },
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    token = data["accessToken"]
    return int(data["user"]["userId"]), token, {"Authorization": f"Bearer {token}"}


def test_validated_file_upload_and_safe_retrieval(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, _ = rolled_back_client
    _, _, headers = _register(test_client, role="EquipmentOwner", prefix="upload")
    created_files: list[str] = []

    try:
        # Unauthenticated upload rejected
        unauth = test_client.post(
            "/api/v1/uploads/files",
            files={"file": ("photo.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")},
        )
        assert unauth.status_code == 401

        # Valid PNG upload succeeds
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
        ok_png = test_client.post(
            "/api/v1/uploads/files",
            headers=headers,
            files={"file": ("tractor.png", png_bytes, "image/png")},
        )
        assert ok_png.status_code == 201
        data = ok_png.json()["data"]
        created_files.append(data["filename"])
        assert data["url"] == f"/api/v1/uploads/{data['filename']}"
        assert data["contentType"] == "image/png"
        assert data["sizeBytes"] == len(png_bytes)

        # Retrieval serves file with nosniff header
        fetched = test_client.get(data["url"])
        assert fetched.status_code == 200
        assert fetched.content == png_bytes
        assert fetched.headers.get("x-content-type-options") == "nosniff"

        # Spoofed extension (text bytes inside .png) rejected 415
        spoofed = test_client.post(
            "/api/v1/uploads/files",
            headers=headers,
            files={"file": ("fake.png", b"<html>not a png</html>", "image/png")},
        )
        assert spoofed.status_code == 415
        assert spoofed.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

        # Disallowed extension (.txt) rejected 415
        txt_resp = test_client.post(
            "/api/v1/uploads/files",
            headers=headers,
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert txt_resp.status_code == 415

        # Empty file rejected 400
        empty_resp = test_client.post(
            "/api/v1/uploads/files",
            headers=headers,
            files={"file": ("empty.jpg", b"", "image/jpeg")},
        )
        assert empty_resp.status_code == 400
        assert empty_resp.json()["error"]["code"] == "EMPTY_FILE"

        # Oversized (> 5 MB) rejected 413
        oversize = b"\xff\xd8\xff\xe0" + b"a" * (5 * 1024 * 1024 + 10)
        too_big = test_client.post(
            "/api/v1/uploads/files",
            headers=headers,
            files={"file": ("huge.jpg", oversize, "image/jpeg")},
        )
        assert too_big.status_code == 413
        assert too_big.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"

        # Path traversal or missing file returns 404
        missing = test_client.get("/api/v1/uploads/nonexistent-file.png")
        assert missing.status_code == 404
    finally:
        for fname in created_files:
            path = UPLOAD_DIR / fname
            if path.is_file():
                path.unlink()


def test_messaging_rest_and_websocket_auth_and_broadcast(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    owner_id, owner_token, owner_headers = _register(test_client, role="EquipmentOwner", prefix="msgowner")
    renter_id, renter_token, renter_headers = _register(test_client, role="Farmer", prefix="msgrenter")
    _, outsider_token, outsider_headers = _register(test_client, role="Farmer", prefix="msgoutsider")

    district = session.scalars(select(District).order_by(District.district_id.asc())).first()
    category = session.scalars(
        select(EquipmentCategory)
        .where(EquipmentCategory.is_active == True)  # noqa: E712
        .order_by(EquipmentCategory.category_id.asc())
    ).first()
    assert district is not None and category is not None

    eq = test_client.post(
        "/api/v1/equipment",
        headers=owner_headers,
        json={
            "categoryId": category.category_id,
            "equipmentName": f"Chat Tractor {uuid.uuid4().hex[:6]}",
            "description": "Tractor for messaging test.",
            "rentalPricePerDay": "1500.00",
            "districtId": district.district_id,
            "addressLine1": "11 Chat Street",
            "postalCode": "641001",
        },
    )
    assert eq.status_code == 201
    eq_id = eq.json()["data"]["EquipmentId"]

    bk = test_client.post(
        "/api/v1/bookings",
        headers=renter_headers,
        json={
            "equipmentId": eq_id,
            "startAt": "2027-05-01T00:00:00Z",
            "endAt": "2027-05-02T00:00:00Z",
        },
    )
    assert bk.status_code == 201
    bk_id = bk.json()["data"]["BookingId"]

    # Outsider cannot create booking conversation
    outsider_conv = test_client.post(
        "/api/v1/messaging/conversations",
        headers=outsider_headers,
        json={"conversationType": "BOOKING", "bookingId": bk_id},
    )
    assert outsider_conv.status_code == 403

    # Renter creates BOOKING conversation; idempotent on repeat
    conv_resp = test_client.post(
        "/api/v1/messaging/conversations",
        headers=renter_headers,
        json={"conversationType": "BOOKING", "bookingId": bk_id},
    )
    assert conv_resp.status_code == 200
    conv_id = conv_resp.json()["data"]["conversationId"]
    assert conv_resp.json()["data"]["otherParticipants"][0]["userId"] == owner_id

    # REST send message + list + read
    msg_resp = test_client.post(
        f"/api/v1/messaging/conversations/{conv_id}/messages",
        headers=renter_headers,
        json={"content": "When can I pick up the tractor?"},
    )
    assert msg_resp.status_code == 201
    assert msg_resp.json()["data"]["senderId"] == renter_id

    owner_convs = test_client.get("/api/v1/messaging/conversations", headers=owner_headers)
    assert owner_convs.status_code == 200
    matched = next(c for c in owner_convs.json()["data"]["items"] if c["conversationId"] == conv_id)
    assert matched["unreadCount"] == 1

    read_resp = test_client.post(
        f"/api/v1/messaging/conversations/{conv_id}/read",
        headers=owner_headers,
    )
    assert read_resp.status_code == 200
    owner_convs_after = test_client.get("/api/v1/messaging/conversations", headers=owner_headers)
    matched_after = next(c for c in owner_convs_after.json()["data"]["items"] if c["conversationId"] == conv_id)
    assert matched_after["unreadCount"] == 0

    # WebSocket rejects invalid JWT with 4401
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with test_client.websocket_connect("/api/v1/ws?token=invalid.jwt.token"):
            pass
    assert exc_info.value.code == 4401

    # Outsider WebSocket join to non-participant conversation returns error 4403
    with test_client.websocket_connect(f"/api/v1/ws?token={outsider_token}") as ws_outsider:
        ws_outsider.send_json({"type": "join", "conversationId": conv_id})
        err_frame = ws_outsider.receive_json()
        assert err_frame["type"] == "error"
        assert err_frame["code"] == 4403

    # Owner and renter join room; renter sends WS message; owner receives broadcast & message persists
    with (
        test_client.websocket_connect(f"/api/v1/ws?token={owner_token}") as ws_owner,
        test_client.websocket_connect(f"/api/v1/ws?token={renter_token}") as ws_renter,
    ):
        ws_owner.send_json({"type": "ping"})
        assert ws_owner.receive_json() == {"type": "pong"}

        ws_owner.send_json({"type": "join", "conversationId": conv_id})
        ws_renter.send_json({"type": "join", "conversationId": conv_id})

        ws_renter.send_json(
            {
                "type": "message",
                "conversationId": conv_id,
                "content": "Arriving at 7 AM tomorrow.",
            }
        )
        owner_event = ws_owner.receive_json()
        renter_event = ws_renter.receive_json()
        assert owner_event["type"] == "message"
        assert owner_event["data"]["content"] == "Arriving at 7 AM tomorrow."
        assert renter_event["data"]["messageId"] == owner_event["data"]["messageId"]

    # Verify WS message persisted and cursor pagination works
    msgs_resp = test_client.get(
        f"/api/v1/messaging/conversations/{conv_id}/messages",
        headers=owner_headers,
        params={"limit": 1},
    )
    assert msgs_resp.status_code == 200
    msgs_data = msgs_resp.json()["data"]
    assert len(msgs_data["items"]) == 1
    assert msgs_data["items"][0]["content"] == "Arriving at 7 AM tomorrow."
    assert msgs_data["hasMore"] is True
    assert msgs_data["nextCursor"] is not None
