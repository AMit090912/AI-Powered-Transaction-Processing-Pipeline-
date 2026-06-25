"""Data access for JobSummary."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.summary import JobSummary
from app.pipeline.types import NarrativeSummary


class SummaryRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, job_id: str, summary: NarrativeSummary) -> JobSummary:
        obj = JobSummary(
            job_id=job_id,
            total_spend_inr=summary.total_spend_inr,
            total_spend_usd=summary.total_spend_usd,
            top_merchants=summary.top_merchants,
            anomaly_count=summary.anomaly_count,
            narrative=summary.narrative,
            risk_level=summary.risk_level,
            llm_failed=summary.llm_failed,
        )
        self.session.add(obj)
        self.session.flush()
        return obj

    def get_by_job(self, job_id: str) -> Optional[JobSummary]:
        return (
            self.session.query(JobSummary)
            .filter(JobSummary.job_id == job_id)
            .first()
        )
