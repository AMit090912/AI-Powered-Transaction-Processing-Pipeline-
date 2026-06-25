"""Job endpoints (assignment §4)."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.presenters import (
    category_breakdown,
    job_to_list_item,
    summary_to_narrative,
    summary_to_stats,
    transaction_to_out,
)
from app.config import get_settings
from app.domain.enums import JobStatus
from app.repositories.job_repository import JobRepository
from app.repositories.summary_repository import SummaryRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.jobs import (
    JobCreatedResponse,
    JobListItem,
    JobResultsResponse,
    JobStatusResponse,
)
from app.services.csv_validator import CsvValidationError, CsvValidator
from app.services.file_storage import FileStorage
from app.services.job_service import JobService
from app.tasks.process_job import process_job

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/upload", status_code=202, response_model=JobCreatedResponse)
async def upload_job(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> JobCreatedResponse:
    """Validate a CSV, create a pending Job, enqueue processing, return the job id."""
    content = await file.read()
    settings = get_settings()
    service = JobService(
        session=db,
        validator=CsvValidator(settings.max_upload_bytes),
        storage=FileStorage(settings.upload_dir),
        enqueue=lambda job_id: process_job.delay(job_id),
    )
    try:
        job = service.create_and_enqueue(file.filename or "upload.csv", content)
    except CsvValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return JobCreatedResponse(
        job_id=job.id,
        status=job.status,
        filename=job.filename,
        row_count_raw=job.row_count_raw,
    )


@router.get("", response_model=List[JobListItem])
def list_jobs(
    status: Optional[str] = Query(default=None, description="Filter by job status"),
    db: Session = Depends(get_db),
) -> List[JobListItem]:
    jobs = JobRepository(db).list(status=status)
    return [job_to_list_item(j) for j in jobs]


@router.get("/{job_id}/status", response_model=JobStatusResponse)
def job_status(job_id: str, db: Session = Depends(get_db)) -> JobStatusResponse:
    job = JobRepository(db).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    summary_stats = None
    if job.status == JobStatus.COMPLETED.value:
        summary = SummaryRepository(db).get_by_job(job_id)
        summary_stats = summary_to_stats(job, summary)

    return JobStatusResponse(
        job_id=job.id,
        status=job.status,
        error_message=job.error_message,
        summary=summary_stats,
    )


@router.get("/{job_id}/results", response_model=JobResultsResponse)
def job_results(job_id: str, db: Session = Depends(get_db)) -> JobResultsResponse:
    job = JobRepository(db).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.COMPLETED.value:
        raise HTTPException(
            status_code=409,
            detail=f"Job is '{job.status}'; results are available only when completed",
        )

    transactions = TransactionRepository(db).list_by_job(job_id)
    summary = SummaryRepository(db).get_by_job(job_id)

    out = [transaction_to_out(t) for t in transactions]
    return JobResultsResponse(
        job_id=job.id,
        status=job.status,
        row_count_raw=job.row_count_raw,
        row_count_clean=job.row_count_clean,
        transactions=out,
        anomalies=[t for t in out if t.is_anomaly],
        category_breakdown=category_breakdown(transactions),
        summary=summary_to_narrative(summary),
    )
