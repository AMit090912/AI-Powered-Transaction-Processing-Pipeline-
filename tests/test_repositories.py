"""Tests for the repository layer against the (SQLite) test database."""
from decimal import Decimal

from app.database import SessionLocal
from app.domain.enums import JobStatus
from app.pipeline.types import CleanTxn, NarrativeSummary
from app.repositories.job_repository import JobRepository
from app.repositories.summary_repository import SummaryRepository
from app.repositories.transaction_repository import TransactionRepository


def test_job_create_list_and_filter():
    session = SessionLocal()
    try:
        jobs = JobRepository(session)
        a = jobs.create("a.csv", row_count_raw=10)
        b = jobs.create("b.csv", row_count_raw=20)
        jobs.mark_completed(b)
        session.commit()

        assert len(jobs.list()) == 2
        completed = jobs.list(status=JobStatus.COMPLETED.value)
        assert [j.id for j in completed] == [b.id]
        assert jobs.get(a.id).status == JobStatus.PENDING.value
    finally:
        session.close()


def test_persist_transactions_and_summary():
    session = SessionLocal()
    try:
        job = JobRepository(session).create("c.csv", row_count_raw=1)
        session.commit()

        txn = CleanTxn(
            txn_id="T1", date=None, merchant="Swiggy", amount=Decimal("123.45"),
            currency="USD", status="SUCCESS", category="Food", account_id="ACC1",
            notes=None, is_anomaly=True, anomaly_reasons=["currency mismatch"],
            llm_category="Food",
        )
        TransactionRepository(session).bulk_create(job.id, [txn])
        SummaryRepository(session).create(
            job.id,
            NarrativeSummary(
                total_spend_inr=Decimal("0"), total_spend_usd=Decimal("123.45"),
                top_merchants=[{"merchant": "Swiggy", "total_spend": "123.45"}],
                anomaly_count=1, narrative="n", risk_level="medium",
            ),
        )
        session.commit()

        rows = TransactionRepository(session).list_by_job(job.id)
        assert len(rows) == 1
        assert rows[0].is_anomaly is True
        assert rows[0].anomaly_reason == "currency mismatch"

        summary = SummaryRepository(session).get_by_job(job.id)
        assert summary.anomaly_count == 1
        assert summary.top_merchants[0]["merchant"] == "Swiggy"
    finally:
        session.close()
