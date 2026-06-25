"""Map ORM models to API response DTOs.

Kept out of the route handlers so the endpoints stay thin and the mapping logic
(effective category, per-category aggregation) is testable on its own.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import List, Optional

from app.models.job import Job
from app.models.summary import JobSummary
from app.models.transaction import Transaction
from app.schemas.jobs import (
    CategoryBreakdownItem,
    JobListItem,
    NarrativeOut,
    SummaryStats,
    TransactionOut,
)


def _effective_category(t: Transaction) -> Optional[str]:
    return t.llm_category or t.category


def transaction_to_out(t: Transaction) -> TransactionOut:
    return TransactionOut(
        id=t.id,
        txn_id=t.txn_id,
        date=t.date,
        merchant=t.merchant,
        amount=float(t.amount or 0),
        currency=t.currency,
        status=t.status,
        category=t.category,
        effective_category=_effective_category(t),
        account_id=t.account_id,
        notes=t.notes,
        is_anomaly=t.is_anomaly,
        anomaly_reason=t.anomaly_reason,
        llm_category=t.llm_category,
        llm_failed=t.llm_failed,
    )


def category_breakdown(transactions: List[Transaction]) -> List[CategoryBreakdownItem]:
    totals = defaultdict(lambda: Decimal("0"))
    counts = defaultdict(int)
    for t in transactions:
        cat = _effective_category(t) or "Uncategorised"
        totals[cat] += Decimal(str(t.amount or 0))
        counts[cat] += 1
    return [
        CategoryBreakdownItem(
            category=cat,
            total_spend=float(totals[cat]),
            transaction_count=counts[cat],
        )
        for cat in sorted(totals, key=lambda c: totals[c], reverse=True)
    ]


def summary_to_narrative(summary: Optional[JobSummary]) -> Optional[NarrativeOut]:
    if summary is None:
        return None
    return NarrativeOut(
        total_spend_inr=float(summary.total_spend_inr or 0),
        total_spend_usd=float(summary.total_spend_usd or 0),
        top_merchants=summary.top_merchants or [],
        anomaly_count=summary.anomaly_count,
        narrative=summary.narrative,
        risk_level=summary.risk_level,
        llm_failed=summary.llm_failed,
    )


def summary_to_stats(job: Job, summary: Optional[JobSummary]) -> Optional[SummaryStats]:
    if summary is None:
        return None
    return SummaryStats(
        row_count_raw=job.row_count_raw,
        row_count_clean=job.row_count_clean,
        anomaly_count=summary.anomaly_count,
        risk_level=summary.risk_level,
        total_spend_inr=float(summary.total_spend_inr or 0),
        total_spend_usd=float(summary.total_spend_usd or 0),
        llm_failed=summary.llm_failed,
    )


def job_to_list_item(job: Job) -> JobListItem:
    return JobListItem(
        id=job.id,
        filename=job.filename,
        status=job.status,
        row_count_raw=job.row_count_raw,
        row_count_clean=job.row_count_clean,
        created_at=job.created_at,
    )
