from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.core.config import Settings, get_settings

logger = logging.getLogger("agrirent.intelligence.database")

_ALLOWED_READ_PREFIX = re.compile(r"^\s*(?:;\s*WITH|WITH|SELECT)\b", re.IGNORECASE)
_FORBIDDEN_WRITE_TOKENS = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)


class Base(DeclarativeBase):
    """Read-only declarative base for AgriRentDB SQLAlchemy models.

    CRITICAL: Never invoke Base.metadata.create_all() against AgriRentDB.
    The intelligence microservice operates strictly read-only over existing tables.
    """


# Reject any non-SELECT SQL statements when read-only mode is enabled.
def _enforce_read_only_sql(
    _conn: Any,
    _cursor: Any,
    statement: str,
    _parameters: Any,
    _context: Any,
    _executemany: bool,
) -> None:
    """Block any non-SELECT SQL statement when DB_READ_ONLY is enabled."""
    stripped = statement.lstrip()
    if not _ALLOWED_READ_PREFIX.match(stripped) or _FORBIDDEN_WRITE_TOKENS.search(stripped):
        raise PermissionError(
            "Intelligence service is strictly read-only; write/DDL SQL statements are prohibited."
        )


# Create the SQLAlchemy SQL Server engine with connection pooling and read-only listener.
def create_sqlserver_engine(settings: Settings | None = None) -> Engine:
    """Create the SQLAlchemy 2.x pyodbc Engine with optional read-only SQL guard."""
    cfg = settings or get_settings()
    db_engine = create_engine(
        cfg.sqlalchemy_database_url,
        poolclass=QueuePool,
        pool_size=cfg.DB_POOL_SIZE,
        max_overflow=cfg.DB_MAX_OVERFLOW,
        pool_timeout=cfg.DB_POOL_TIMEOUT,
        pool_recycle=cfg.DB_POOL_RECYCLE,
        pool_pre_ping=True,
        echo=cfg.DB_ECHO,
        future=True,
    )
    if cfg.DB_READ_ONLY:
        event.listen(db_engine, "before_cursor_execute", _enforce_read_only_sql)
    return db_engine


engine: Engine = create_sqlserver_engine()

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


# Probe SQL Server connectivity and return database health metadata.
def check_db_health(db_engine: Engine | None = None) -> dict[str, Any]:
    """Run a lightweight read-only SQL Server connectivity and schema count check."""
    target_engine = db_engine or engine
    try:
        with target_engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT DB_NAME() AS database_name, "
                    "CAST(SERVERPROPERTY('ProductVersion') AS NVARCHAR(128)) AS server_version, "
                    "(SELECT COUNT(*) FROM sys.tables) AS table_count"
                )
            ).mappings().one()
            return {
                "connected": True,
                "read_only": get_settings().DB_READ_ONLY,
                "database": str(row["database_name"]),
                "server_version": str(row["server_version"]),
                "table_count": int(row["table_count"]),
            }
    except SQLAlchemyError as exc:
        logger.error("SQL Server health check failed: %s", exc)
        return {
            "connected": False,
            "error": str(exc.__class__.__name__),
        }
