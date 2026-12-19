from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import engine


def test_liveness_health(client: TestClient) -> None:
    resp = client.get("/api/v1/health", headers={"X-Request-Id": "test-req-001"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["readOnly"] is True
    assert resp.headers["X-Request-Id"] == "test-req-001"
    assert "X-Process-Time-Ms" in resp.headers


def test_database_health_live_agrirentdb(client: TestClient) -> None:
    resp = client.get("/api/v1/health/db")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["connected"] is True
    assert body["data"]["read_only"] is True
    assert body["data"]["database"] == "AgriRentDB"
    assert body["data"]["table_count"] == 30


def test_database_health_handles_failure_cleanly(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.api.v1.endpoints import health as health_mod

    monkeypatch.setattr(
        health_mod,
        "check_db_health",
        lambda: {"connected": False, "error": "OperationalError"},
    )
    resp = client.get("/api/v1/health/db")
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_read_only_odbc_connection_string() -> None:
    settings = Settings()
    odbc = settings.build_odbc_connection_string()
    assert "ODBC Driver 18 for SQL Server" in odbc
    assert "Trusted_Connection=yes" in odbc
    assert "ApplicationIntent=ReadOnly" in odbc
    assert r"SERVER=THEJAS\SQLEXPRESS" in odbc
    assert "DATABASE=AgriRentDB" in odbc


def test_read_only_sql_guard_blocks_writes() -> None:
    with engine.connect() as conn:
        with pytest.raises(PermissionError, match="strictly read-only"):
            conn.execute(text("DELETE FROM agri.Crops WHERE CropId = -1"))
