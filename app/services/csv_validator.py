"""Upload validation (assignment: POST /jobs/upload must validate the CSV)."""
from __future__ import annotations

import csv
import io
from typing import Iterable, Set

# Columns the pipeline relies on. The provided file contains exactly these.
REQUIRED_COLUMNS: Set[str] = {
    "txn_id", "date", "merchant", "amount",
    "currency", "status", "category", "account_id", "notes",
}


class CsvValidationError(Exception):
    """Raised for any invalid upload; surfaced by the API as HTTP 400."""


class CsvValidator:
    def __init__(self, max_bytes: int, required_columns: Iterable[str] = REQUIRED_COLUMNS):
        self.max_bytes = max_bytes
        self.required_columns = set(required_columns)

    def validate(self, filename: str, content: bytes) -> int:
        """Validate the upload and return the number of data rows."""
        if not filename or not filename.lower().endswith(".csv"):
            raise CsvValidationError("File must have a .csv extension")
        if not content or not content.strip():
            raise CsvValidationError("File is empty")
        if len(content) > self.max_bytes:
            raise CsvValidationError(
                f"File exceeds the maximum size of {self.max_bytes} bytes"
            )
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise CsvValidationError("File is not valid UTF-8 text") from exc

        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None:
            raise CsvValidationError("CSV has no header row")

        headers = {(h or "").strip() for h in reader.fieldnames}
        missing = self.required_columns - headers
        if missing:
            raise CsvValidationError(f"Missing required columns: {sorted(missing)}")

        row_count = sum(1 for _ in reader)
        if row_count == 0:
            raise CsvValidationError("CSV contains a header but no data rows")
        return row_count
