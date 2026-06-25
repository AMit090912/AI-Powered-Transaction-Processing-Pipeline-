"""Test configuration.

Environment is set BEFORE any app import so the cached Settings / DB engine bind
to a local SQLite file and Celery runs tasks synchronously (eager). No Postgres,
Redis, Docker, or network is required to run the suite.
"""
import os
import pathlib
import tempfile

_TMP = pathlib.Path(tempfile.gettempdir())
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'txn_pipeline_test.db').as_posix()}"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["UPLOAD_DIR"] = str(_TMP / "txn_pipeline_uploads")
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ.pop("GROQ_API_KEY", None)  # force the deterministic fallback in tests

import pytest  # noqa: E402

from app import models  # noqa: E402,F401  (register models on Base.metadata)
from app.database import Base, engine  # noqa: E402

SAMPLE_CSV = pathlib.Path(__file__).resolve().parents[1] / "sample_data" / "transactions.csv"


@pytest.fixture(autouse=True)
def _fresh_db():
    """Recreate the schema before every test for isolation."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_csv_bytes() -> bytes:
    return SAMPLE_CSV.read_bytes()


@pytest.fixture
def sample_rows():
    import csv
    import io

    text = SAMPLE_CSV.read_text(encoding="utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))
