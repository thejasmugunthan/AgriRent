from __future__ import annotations

import pytest
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import engine
from app.dependencies.db import get_db


def test_odbc_windows_auth_connection_string() -> None:
    settings = Settings(
        DB_SERVER=r"THEJAS\SQLEXPRESS",
        DB_NAME="AgriRentDB",
        DB_TRUSTED_CONNECTION=True,
        DB_TRUST_SERVER_CERTIFICATE=True,
    )
    odbc = settings.build_odbc_connection_string()
    assert "Trusted_Connection=yes" in odbc
    assert r"SERVER=THEJAS\SQLEXPRESS" in odbc
    assert "DATABASE=AgriRentDB" in odbc
    assert "UID=" not in odbc


def test_odbc_sql_auth_requires_credentials() -> None:
    settings = Settings(DB_TRUSTED_CONNECTION=False, DB_USERNAME=None, DB_PASSWORD=None)
    with pytest.raises(ValueError, match="DB_USERNAME and DB_PASSWORD"):
        settings.build_odbc_connection_string()


def test_get_db_rolls_back_on_exception() -> None:
    gen = get_db()
    session = next(gen)
    assert session.is_active
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("Simulated failure"))


def test_read_only_seed_reference_tables() -> None:
    with engine.connect() as conn:
        roles_count = conn.execute(text("SELECT COUNT(*) FROM auth.Roles")).scalar_one()
        crops_count = conn.execute(text("SELECT COUNT(*) FROM agri.Crops")).scalar_one()
        states_count = conn.execute(text("SELECT COUNT(*) FROM core.States")).scalar_one()

    assert roles_count == 4
    assert crops_count == 17
    assert states_count == 36
