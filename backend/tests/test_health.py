from __future__ import annotations

from fastapi.testclient import TestClient


def test_liveness_health(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert "X-Request-Id" in resp.headers


def test_database_health_live_agrirentdb(client: TestClient) -> None:
    resp = client.get("/api/v1/health/db")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["connected"] is True
    assert body["data"]["database"] == "AgriRentDB"
    assert body["data"]["table_count"] == 30


def test_database_health_handles_failure_cleanly(
    client: TestClient, monkeypatch: object
) -> None:
    from app.api.v1.endpoints import health as health_mod

    monkeypatch.setattr(  # type: ignore[attr-defined]
        health_mod,
        "check_db_health",
        lambda: {"connected": False, "error": "OperationalError"},
    )
    resp = client.get("/api/v1/health/db")
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
