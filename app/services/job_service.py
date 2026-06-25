"""Orchestrates the upload use case: validate -> persist -> store file -> enqueue.

The enqueue function is injected so the service has no hard dependency on Celery
and is trivial to unit-test.
"""
from __future__ import annotations

from typing import Callable

from sqlalchemy.orm import Session

from app.models.job import Job
from app.repositories.job_repository import JobRepository
from app.services.csv_validator import CsvValidator
from app.services.file_storage import FileStorage


class JobService:
    def __init__(
        self,
        session: Session,
        validator: CsvValidator,
        storage: FileStorage,
        enqueue: Callable[[str], None],
    ):
        self.session = session
        self.validator = validator
        self.storage = storage
        self.enqueue = enqueue

    def create_and_enqueue(self, filename: str, content: bytes) -> Job:
        row_count = self.validator.validate(filename, content)

        job = JobRepository(self.session).create(filename=filename, row_count_raw=row_count)
        # Commit so the row is visible to the worker before we hand off the job.
        self.session.commit()

        # Store the raw file, then enqueue — both must happen after the commit so
        # the worker is guaranteed to find both the Job row and the file.
        self.storage.save(job.id, content)
        self.enqueue(job.id)
        return job
