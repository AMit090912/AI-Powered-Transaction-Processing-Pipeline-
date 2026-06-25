"""Plain dataclasses that flow through the pipeline.

The pipeline operates entirely on these in-memory structures — it has no
dependency on the ORM, the database, or the network. That isolation is what lets
the whole pipeline be unit-tested deterministically (assignment §5 logic) without
spinning up Postgres or calling an LLM.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import List, Optional


@dataclass
class CleanTxn:
    """A single transaction after cleaning, carrying anomaly/LLM annotations."""

    txn_id: Optional[str]
    date: Optional[date]
    merchant: str
    amount: Decimal
    currency: str
    status: str
    category: str
    account_id: Optional[str]
    notes: Optional[str]
    # True when the source row had no category (these rows go to the LLM).
    original_category_blank: bool = False
    # Anomaly annotations (set by AnomalyDetector).
    is_anomaly: bool = False
    anomaly_reasons: List[str] = field(default_factory=list)
    # LLM annotations (set by TransactionClassifier).
    llm_category: Optional[str] = None
    llm_raw_response: Optional[str] = None
    llm_failed: bool = False

    @property
    def effective_category(self) -> str:
        """Category to use downstream: the LLM's answer if present, else the cleaned one."""
        return self.llm_category or self.category


@dataclass
class NarrativeSummary:
    """Structured job summary (assignment §5d)."""

    total_spend_inr: Decimal
    total_spend_usd: Decimal
    top_merchants: List[dict]
    anomaly_count: int
    narrative: str
    risk_level: str
    llm_failed: bool = False


@dataclass
class PipelineResult:
    """Everything a pipeline run produces, ready for persistence."""

    clean_txns: List[CleanTxn]
    summary: NarrativeSummary
    row_count_raw: int
    row_count_clean: int
