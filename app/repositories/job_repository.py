"""Data access for Job (Repository pattern).

Keeping all persistence behind repositories means services and tasks depend on
intent-revealing methods, not on ORM/query details — which also makes the data
layer swappable and easy to mock.
"""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from app.domain.enums import JobStatus
from app.models._helpers import utcnow
from app.models.job import Job


class JobRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, filename: str, row_count_raw: int = 0) -> Job:
        job = Job(
            filename=filename,
            status=JobStatus.PENDING.value,
            row_count_raw=row_count_raw,
        )
        self.session.add(job)
        self.session.flush()  # populate job.id without committing
        return job

    def get(self, job_id: str) -> Optional[Job]:
        return self.session.get(Job, job_id)

    def list(self, status: Optional[str] = None) -> List[Job]:
        query = self.session.query(Job).order_by(Job.created_at.desc())
        if status:
            query = query.filter(Job.status == status)
        return query.all()

    def set_status(self, job: Job, status: str) -> None:
        job.status = status
        self.session.flush()

    def set_counts(self, job: Job, row_count_raw: int, row_count_clean: int) -> None:
        job.row_count_raw = row_count_raw
        job.row_count_clean = row_count_clean
        self.session.flush()

    def mark_completed(self, job: Job) -> None:
        job.status = JobStatus.COMPLETED.value
        job.completed_at = utcnow()
        self.session.flush()

    def mark_failed(self, job: Job, message: str) -> None:
        job.status = JobStatus.FAILED.value
        job.error_message = (message or "")[:1000]
        job.completed_at = utcnow()
        self.session.flush()
