"""Step (a): data cleaning.

Normalises dates to ISO 8601, strips currency symbols from amounts, upper-cases
status and currency, fills blank categories with 'Uncategorised', and removes
exact-duplicate rows.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import List, Optional, Tuple

from app.domain.constants import UNCATEGORISED
from app.pipeline.types import CleanTxn

# Fields compared (verbatim) to detect exact-duplicate rows.
_RAW_FIELDS = (
    "txn_id", "date", "merchant", "amount",
    "currency", "status", "category", "account_id", "notes",
)


class DataCleaner:
    """Cleans a list of raw CSV row dicts into a list of :class:`CleanTxn`."""

    # Tried in order; the first format that parses wins. Explicit formats avoid
    # the ambiguity of a generic parser (e.g. is ``04-09`` day-month or month-day?).
    DATE_FORMATS = ("%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d")

    def clean(self, rows: List[dict]) -> Tuple[List[CleanTxn], int, int]:
        """Return ``(clean_txns, row_count_raw, row_count_clean)``."""
        raw_count = len(rows)
        seen = set()
        clean_txns: List[CleanTxn] = []
        for row in rows:
            key = self._dedup_key(row)
            if key in seen:
                continue
            seen.add(key)
            clean_txns.append(self._clean_row(row))
        return clean_txns, raw_count, len(clean_txns)

    # --- internals -------------------------------------------------------

    def _dedup_key(self, row: dict) -> tuple:
        return tuple((row.get(f) or "").strip() for f in _RAW_FIELDS)

    def _clean_row(self, row: dict) -> CleanTxn:
        category_raw = (row.get("category") or "").strip()
        original_blank = category_raw == ""
        return CleanTxn(
            txn_id=(row.get("txn_id") or "").strip() or None,
            date=self._parse_date((row.get("date") or "").strip()),
            merchant=(row.get("merchant") or "").strip(),
            amount=self._parse_amount((row.get("amount") or "").strip()),
            currency=(row.get("currency") or "").strip().upper(),
            status=(row.get("status") or "").strip().upper(),
            category=UNCATEGORISED if original_blank else category_raw,
            account_id=(row.get("account_id") or "").strip() or None,
            notes=(row.get("notes") or "").strip() or None,
            original_category_blank=original_blank,
        )

    def _parse_date(self, value: str) -> Optional[date]:
        for fmt in self.DATE_FORMATS:
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
        return None

    def _parse_amount(self, value: str) -> Decimal:
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            return Decimal("0")
