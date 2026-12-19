from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import RefreshToken, User
from app.models.core import Address, AuditLog, District


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_login_me_and_role_aliases(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    uid = uuid.uuid4().hex[:8]
    farmer_email = f"farmer.{uid}@example.com"
    owner_email = f"owner.{uid}@example.com"

    # Register Farmer using 'renter' alias and 10-digit Indian mobile normalization
    reg_farmer = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": "Kavitha",
            "lastName": "Rao",
            "email": farmer_email,
            "password": "StrongPassword!1",
            "phoneNumber": "9876543210",
            "role": "renter",
        },
    )
    assert reg_farmer.status_code == 201
    farmer_body = reg_farmer.json()
    assert farmer_body["success"] is True
    assert farmer_body["data"]["tokenType"] == "bearer"
    assert farmer_body["data"]["user"]["roles"] == ["Farmer"]
    assert farmer_body["data"]["user"]["phoneNumber"] == "+919876543210"
    assert "refresh_token" in reg_farmer.cookies

    # Register EquipmentOwner using 'owner' alias
    reg_owner = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": "Suresh",
            "lastName": "Patel",
            "email": owner_email,
            "password": "StrongPassword!2",
            "role": "owner",
        },
    )
    assert reg_owner.status_code == 201
    assert reg_owner.json()["data"]["user"]["roles"] == ["EquipmentOwner"]

    # Duplicate email (case-insensitive) returns 409
    dup_resp = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": "Dup",
            "lastName": "User",
            "email": farmer_email.upper(),
            "password": "StrongPassword!1",
            "role": "Farmer",
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    # Audit log entry recorded
    farmer_id = farmer_body["data"]["user"]["userId"]
    audit = session.scalars(
        select(AuditLog).where(
            AuditLog.user_id == farmer_id,
            AuditLog.table_name == "Users",
            AuditLog.action_type == "INSERT",
        )
    ).first()
    assert audit is not None

    # GET /auth/me with access token and without token
    access_token = farmer_body["data"]["accessToken"]
    me_resp = test_client.get("/api/v1/auth/me", headers=_auth_headers(access_token))
    assert me_resp.status_code == 200
    assert me_resp.json()["data"]["email"] == farmer_email

    unauth_me = test_client.get("/api/v1/auth/me")
    assert unauth_me.status_code == 401
    assert unauth_me.json()["error"]["code"] == "UNAUTHORIZED"

    # Login with valid credentials
    login_resp = test_client.post(
        "/api/v1/auth/login",
        json={"email": farmer_email, "password": "StrongPassword!1"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["data"]["user"]["userId"] == farmer_id
    assert "refresh_token" in login_resp.cookies


def test_login_lockout_after_five_failures_and_inactive_user(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    uid = uuid.uuid4().hex[:8]
    email = f"lockout.{uid}@example.com"

    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": "Lock",
            "lastName": "Test",
            "email": email,
            "password": "CorrectPassword!9",
            "role": "Farmer",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["data"]["user"]["userId"]

    for attempt in range(4):
        bad = test_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword!0"},
        )
        assert bad.status_code == 401, f"Attempt {attempt + 1} expected 401"
        assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # 5th failed attempt triggers lockout
    fifth = test_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword!0"},
    )
    assert fifth.status_code == 403
    assert fifth.json()["error"]["code"] == "ACCOUNT_LOCKED"

    user = session.scalars(select(User).where(User.user_id == user_id)).one()
    assert user.is_locked is True
    assert user.failed_login_attempts == 5
    assert user.lockout_end is not None
    assert user.lockout_end > datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10)

    # Even with the correct password, login remains locked
    locked_correct = test_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "CorrectPassword!9"},
    )
    assert locked_correct.status_code == 403
    assert locked_correct.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Inactive account returns 403 ACCOUNT_INACTIVE
    user.is_locked = False
    user.lockout_end = None
    user.is_active = False
    session.flush()
    inactive_resp = test_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "CorrectPassword!9"},
    )
    assert inactive_resp.status_code == 403
    assert inactive_resp.json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_refresh_rotation_replay_detection_and_logout(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    uid = uuid.uuid4().hex[:8]
    email = f"refresh.{uid}@example.com"

    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": "Token",
            "lastName": "Rotator",
            "email": email,
            "password": "StrongPassword!1",
            "role": "Farmer",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["data"]["user"]["userId"]
    token_1 = reg.cookies.get("refresh_token")
    assert token_1 is not None

    # Rotate token_1 -> token_2 using cookie
    ref_1 = test_client.post("/api/v1/auth/refresh")
    assert ref_1.status_code == 200
    token_2 = ref_1.cookies.get("refresh_token")
    assert token_2 is not None
    assert token_2 != token_1

    row_1 = session.scalars(
        select(RefreshToken).where(
            RefreshToken.token_hash == hashlib.sha256(token_1.encode("utf-8")).digest()
        )
    ).one()
    row_2 = session.scalars(
        select(RefreshToken).where(
            RefreshToken.token_hash == hashlib.sha256(token_2.encode("utf-8")).digest()
        )
    ).one()
    assert row_1.revoked_at is not None
    assert row_1.replaced_by_token_id == row_2.refresh_token_id
    assert row_1.token_family_id == row_2.token_family_id
    assert row_2.revoked_at is None

    # Replaying revoked token_1 must return 401 and revoke the entire family (including token_2)
    test_client.cookies.clear()
    replay = test_client.post("/api/v1/auth/refresh", json={"refreshToken": token_1})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    session.expire_all()
    row_2_after = session.scalars(
        select(RefreshToken).where(RefreshToken.refresh_token_id == row_2.refresh_token_id)
    ).one()
    assert row_2_after.revoked_at is not None

    # Subsequent login gives fresh family, logout revokes it
    login_2 = test_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!1"},
    )
    assert login_2.status_code == 200
    token_3 = login_2.cookies.get("refresh_token")
    assert token_3 is not None

    logout_resp = test_client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200
    assert logout_resp.json()["data"]["loggedOut"] is True
    row_3 = session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.token_hash == hashlib.sha256(token_3.encode("utf-8")).digest(),
        )
    ).one()
    assert row_3.revoked_at is not None


def test_user_profile_rowversion_addresses_and_locations(
    rolled_back_client: tuple[TestClient, Session],
) -> None:
    test_client, session = rolled_back_client
    uid = uuid.uuid4().hex[:8]

    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "firstName": "Meena",
            "lastName": "Devi",
            "email": f"profile.{uid}@example.com",
            "password": "StrongPassword!1",
            "role": "Farmer",
        },
    )
    assert reg.status_code == 201
    headers = _auth_headers(reg.json()["data"]["accessToken"])

    # Locations states and districts
    states_resp = test_client.get("/api/v1/locations/states")
    assert states_resp.status_code == 200
    states = states_resp.json()["data"]["items"]
    assert len(states) == 36

    district = session.scalars(select(District).order_by(District.district_id.asc())).first()
    assert district is not None
    dist_resp = test_client.get(
        "/api/v1/locations/districts",
        params={"stateId": district.state_id},
    )
    assert dist_resp.status_code == 200
    dist_items = dist_resp.json()["data"]["items"]
    assert any(d["districtId"] == district.district_id for d in dist_items)

    # Profile GET + PATCH with RowVersion optimistic concurrency
    prof = test_client.get("/api/v1/users/me", headers=headers)
    assert prof.status_code == 200
    rv_1 = prof.json()["data"]["rowVersion"]

    upd = test_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"firstName": "Meenakshi", "phoneNumber": "9876501234", "rowVersion": rv_1},
    )
    assert upd.status_code == 200
    assert upd.json()["data"]["firstName"] == "Meenakshi"
    assert upd.json()["data"]["phoneNumber"] == "+919876501234"
    rv_2 = upd.json()["data"]["rowVersion"]
    assert rv_2 != rv_1

    stale = test_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"lastName": "Stale", "rowVersion": rv_1},
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "CONFLICT"

    # Address CRUD + default exclusivity + soft delete
    addr1 = test_client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "addressType": "HOME",
            "addressLine1": "10 Main Street",
            "locality": "Pollachi",
            "districtId": district.district_id,
            "postalCode": "642001",
            "isDefault": True,
        },
    )
    assert addr1.status_code == 201
    addr1_id = addr1.json()["data"]["addressId"]
    assert addr1.json()["data"]["isDefault"] is True

    addr2 = test_client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "addressType": "DELIVERY",
            "addressLine1": "25 Farm Lane",
            "districtId": district.district_id,
            "postalCode": "642002",
            "isDefault": True,
        },
    )
    assert addr2.status_code == 201
    addr2_id = addr2.json()["data"]["addressId"]

    list_resp = test_client.get("/api/v1/users/me/addresses", headers=headers)
    assert list_resp.status_code == 200
    addrs = {a["addressId"]: a for a in list_resp.json()["data"]["items"]}
    assert addrs[addr1_id]["isDefault"] is False
    assert addrs[addr2_id]["isDefault"] is True

    patch_addr = test_client.patch(
        f"/api/v1/users/me/addresses/{addr1_id}",
        headers=headers,
        json={"village": "Anaimalai", "rowVersion": addrs[addr1_id]["rowVersion"]},
    )
    assert patch_addr.status_code == 200
    assert patch_addr.json()["data"]["village"] == "Anaimalai"

    del_addr = test_client.delete(f"/api/v1/users/me/addresses/{addr1_id}", headers=headers)
    assert del_addr.status_code == 200
    assert del_addr.json()["data"]["deleted"] is True

    addr1_db = session.scalars(select(Address).where(Address.address_id == addr1_id)).one()
    assert addr1_db.is_active is False
