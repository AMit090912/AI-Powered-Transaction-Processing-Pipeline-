"""FastAPI dependencies."""
from typing import Iterator

from sqlalchemy.orm import Session

from app.database import SessionLocal


def get_db() -> Iterator[Session]:
    """Yield a request-scoped DB session, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
