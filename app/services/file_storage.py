"""Raw-upload persistence.

The API writes the uploaded CSV here (a shared volume in Docker); the worker
reads it back by job id. Isolating file I/O behind one class keeps that concern
in a single place and makes the storage backend swappable — at scale this is the
seam where local disk is replaced by object storage (S3/GCS).
"""
from __future__ import annotations

import csv
import os
from typing import List


class FileStorage:
    def __init__(self, upload_dir: str):
        self.upload_dir = upload_dir

    def _path(self, job_id: str) -> str:
        return os.path.join(self.upload_dir, f"{job_id}.csv")

    def save(self, job_id: str, content: bytes) -> str:
        os.makedirs(self.upload_dir, exist_ok=True)
        path = self._path(job_id)
        with open(path, "wb") as fh:
            fh.write(content)
        return path

    def read_rows(self, job_id: str) -> List[dict]:
        # utf-8-sig transparently strips a BOM if present.
        with open(self._path(job_id), newline="", encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))
