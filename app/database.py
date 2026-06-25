"""Database engine, session factory and schema bootstrap.

Tables are created idempotently via :func:`init_db` at API startup (and on worker
ready) so that ``docker compose up`` requires no manual migration step. For a
production system this would be replaced by Alembic migrations (see README).
"""
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import get_settings

_settings = get_settings()

# SQLite (used in tests) needs ``check_same_thread`` disabled so the eager Celery
# task and the request thread can share one file-backed database.
_connect_args = {}
if _settings.database_url.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}

engine = create_engine(
    _settings.database_url,
    connect_args=_connect_args,
    pool_pre_ping=True,  # transparently recover from dropped Postgres connections
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,  # keep ORM objects usable after commit (returned from repos)
    future=True,
)

Base = declarative_base()


def init_db() -> None:
    """Create all tables if they do not already exist (idempotent)."""
    from app import models  # noqa: F401  (ensure models are registered on Base.metadata)

    Base.metadata.create_all(bind=engine)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional session scope: commit on success, rollback on error, always close."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
