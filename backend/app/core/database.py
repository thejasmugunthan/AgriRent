from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool, QueuePool

from app.core.config import Settings, get_settings

logger = logging.getLogger("agrirent.database")


class Base(DeclarativeBase):
    """Declarative base for AgriRentDB SQLAlchemy models.

    CRITICAL: Never invoke Base.metadata.create_all() against AgriRentDB.
    Tables already exist in Microsoft SQL Server across 8 schemas.
    """


# Create the SQLAlchemy SQL Server engine with connection pooling (or NullPool on Lambda).
def create_sqlserver_engine(settings: Settings | None = None) -> Engine:
    cfg = settings or get_settings()
    if cfg.DB_USE_NULL_POOL:
        return create_engine(
            cfg.sqlalchemy_database_url,
            poolclass=NullPool,
            echo=cfg.DB_ECHO,
            future=True,
        )
    return create_engine(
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
