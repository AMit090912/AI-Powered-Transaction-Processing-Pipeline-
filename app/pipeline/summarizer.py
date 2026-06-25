"""Step (d): single-call LLM narrative summary.

Factual figures (totals, top merchants, anomaly count, category breakdown) are
computed here, deterministically, and passed to the LLM as context; the LLM
supplies only the narrative and risk level. If the LLM call fails, a deterministic
summary is returned with ``llm_failed=True`` so the job still completes.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import List

from app.llm.base import LLMClient, LLMError, SummaryContext
from app.pipeline.types import CleanTxn, NarrativeSummary


class NarrativeSummarizer:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    def summarize(self, txns: List[CleanTxn]) -> NarrativeSummary:
        ctx = self._build_context(txns)
        try:
            return self.llm.summarize(ctx)
        except LLMError:
            return self._fallback(ctx)

    def _build_context(self, txns: List[CleanTxn]) -> SummaryContext:
        total_inr = sum((t.amount for t in txns if t.currency == "INR"), Decimal("0"))
        total_usd = sum((t.amount for t in txns if t.currency == "USD"), Decimal("0"))

        spend_by_merchant = defaultdict(lambda: Decimal("0"))
        for t in txns:
            spend_by_merchant[t.merchant] += t.amount
        top = sorted(spend_by_merchant.items(), key=lambda kv: kv[1], reverse=True)[:3]
        top_merchants = [{"merchant": m, "total_spend": str(v)} for m, v in top]

        breakdown = defaultdict(lambda: Decimal("0"))
        for t in txns:
            breakdown[t.effective_category] += t.amount
        category_breakdown = {k: str(v) for k, v in breakdown.items()}

        return SummaryContext(
            total_spend_inr=total_inr,
            total_spend_usd=total_usd,
            top_merchants=top_merchants,
            anomaly_count=sum(1 for t in txns if t.is_anomaly),
            transaction_count=len(txns),
            category_breakdown=category_breakdown,
        )

    def _fallback(self, ctx: SummaryContext) -> NarrativeSummary:
        from app.llm.fallback_client import DeterministicLLMClient

        summary = DeterministicLLMClient().summarize(ctx)
        summary.llm_failed = True  # signal that the real LLM call did not succeed
        return summary
