"""The asynchronous job: run the pipeline and persist results.

Failure semantics (assignment §5e): an LLM failure never reaches here — it is
contained inside the pipeline as ``llm_failed``. Any *other* unexpected error
marks the Job ``failed`` with a message (a domain outcome surfaced by the polling
API), rather than leaving the job stuck.
"""
from __future__ import annotations

import logging

from app.config import get_settings
from app.database import session_scope
from app.domain.enums import JobStatus
from app.pipeline.runner import build_pipeline_runner
from app.repositories.job_repository import JobRepository
from app.repositories.summary_repository import SummaryRepository
from app.repositories.transaction_repository import TransactionRepository
from app.services.file_storage import FileStorage
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="process_job")
def process_job(job_id: str) -> str:
    settings = get_settings()

    # 1. Mark processing.
    with session_scope() as session:
        job = JobRepository(session).get(job_id)
        if job is None:
            logger.warning("process_job: job %s not found", job_id)
            return "not_found"
        JobRepository(session).set_status(job, JobStatus.PROCESSING.value)

    # 2. Run the pipeline and persist, or record failure.
    try:
        rows = FileStorage(settings.upload_dir).read_rows(job_id)
        result = build_pipeline_runner(settings).run(rows)

        with session_scope() as session:
            jobs = JobRepository(session)
            job = jobs.get(job_id)
            jobs.set_counts(job, result.row_count_raw, result.row_count_clean)
            TransactionRepository(session).bulk_create(job_id, result.clean_txns)
            SummaryRepository(session).create(job_id, result.summary)
            jobs.mark_completed(job)
        logger.info("process_job: job %s completed (%s rows)", job_id, result.row_count_clean)
        return "completed"
    except Exception as exc:  # noqa: BLE001 - job-level failure is a domain outcome
        logger.exception("process_job: job %s failed", job_id)
        with session_scope() as session:
            job = JobRepository(session).get(job_id)
            if job is not None:
                JobRepository(session).mark_failed(job, str(exc))
        return "failed"
