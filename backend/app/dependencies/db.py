from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.core.database import SessionLocal


# Yield a SQLAlchemy session and ensure rollback on exception and close on exit.
def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy Session and ensure rollback on failure and close on exit."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
