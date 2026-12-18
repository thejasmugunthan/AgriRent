from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.core.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Yield a read-only SQLAlchemy Session and always roll back on exit."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()
