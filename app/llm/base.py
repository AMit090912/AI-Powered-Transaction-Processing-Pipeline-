"""LLM abstraction layer.

``LLMClient`` is the single interface the pipeline depends on (Dependency
Inversion). Two implementations satisfy it interchangeably (Liskov): a real
Groq-backed client and a deterministic, offline fallback. The pipeline neither
knows nor cares which one it holds.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import List, Optional

from app.pipeline.types import NarrativeSummary


class LLMError(Exception):
    """Raised when an LLM call cannot produce a usable result after retries."""


@dataclass
class ClassifyItem:
    """Minimal transaction context handed to the classifier."""

    txn_id: Optional[str]
    merchant: str
    amount: Decimal
    notes: Optional[str]


@dataclass
class SummaryContext:
    """Pre-computed factual context handed to the summariser.

    Numeric facts (totals, top merchants, anomaly count) are computed in code —
    not by the model — so the figures are always exact. The model is asked only
    for the qualitative narrative and risk level.
    """

    total_spend_inr: Decimal
    total_spend_usd: Decimal
    top_merchants: List[dict]
    anomaly_count: int
    transaction_count: int
    category_breakdown: dict


class LLMClient(ABC):
    @abstractmethod
    def classify(self, items: List[ClassifyItem]) -> List[str]:
        """Return a category for each item, in the same order. One call per batch."""

    @abstractmethod
    def summarize(self, ctx: SummaryContext) -> NarrativeSummary:
        """Produce the structured job summary from pre-computed context."""
