"""Pydantic response models (API DTOs), kept separate from the ORM models."""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel


class JobCreatedResponse(BaseModel):
    job_id: str
    status: str
    filename: str
    row_count_raw: int


class SummaryStats(BaseModel):
    """High-level stats embedded in the status response when completed."""

    row_count_raw: int
    row_count_clean: int
    anomaly_count: int
    risk_level: Optional[str]
    total_spend_inr: float
    total_spend_usd: float
    llm_failed: bool


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    error_message: Optional[str] = None
    summary: Optional[SummaryStats] = None


class TransactionOut(BaseModel):
    id: str
    txn_id: Optional[str]
    date: Optional[date]
    merchant: str
    amount: float
    currency: Optional[str]
    status: Optional[str]
    category: Optional[str]
    effective_category: Optional[str]
    account_id: Optional[str]
    notes: Optional[str]
    is_anomaly: bool
    anomaly_reason: Optional[str]
    llm_category: Optional[str]
    llm_failed: bool


class CategoryBreakdownItem(BaseModel):
    category: str
    total_spend: float
    transaction_count: int


class NarrativeOut(BaseModel):
    total_spend_inr: float
    total_spend_usd: float
    top_merchants: List[dict]
    anomaly_count: int
    narrative: Optional[str]
    risk_level: Optional[str]
    llm_failed: bool


class JobResultsResponse(BaseModel):
    job_id: str
    status: str
    row_count_raw: int
    row_count_clean: int
    transactions: List[TransactionOut]
    anomalies: List[TransactionOut]
    category_breakdown: List[CategoryBreakdownItem]
    summary: Optional[NarrativeOut]


class JobListItem(BaseModel):
    id: str
    filename: str
    status: str
    row_count_raw: int
    row_count_clean: int
    created_at: datetime
