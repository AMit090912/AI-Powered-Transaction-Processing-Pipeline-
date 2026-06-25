"""Data access for Transaction."""
from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.pipeline.types import CleanTxn


class TransactionRepository:
    def __init__(self, session: Session):
        self.session = session

    def bulk_create(self, job_id: str, clean_txns: List[CleanTxn]) -> None:
        objects = [self._to_orm(job_id, t) for t in clean_txns]
        self.session.add_all(objects)
        self.session.flush()

    def list_by_job(self, job_id: str) -> List[Transaction]:
        return (
            self.session.query(Transaction)
            .filter(Transaction.job_id == job_id)
            .order_by(Transaction.date.asc())
            .all()
        )

    @staticmethod
    def _to_orm(job_id: str, t: CleanTxn) -> Transaction:
        return Transaction(
            job_id=job_id,
            txn_id=t.txn_id,
            date=t.date,
            merchant=t.merchant,
            amount=t.amount,
            currency=t.currency,
            status=t.status,
            category=t.category,
            account_id=t.account_id,
            notes=t.notes,
            is_anomaly=t.is_anomaly,
            anomaly_reason="; ".join(t.anomaly_reasons) or None,
            llm_category=t.llm_category,
            llm_raw_response=t.llm_raw_response,
            llm_failed=t.llm_failed,
        )
