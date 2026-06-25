"""Unit tests for the LLM layer: fallback client, retry, factory."""
from decimal import Decimal

import pytest

from app.config import Settings
from app.llm.base import ClassifyItem, LLMClient, SummaryContext
from app.llm.factory import build_llm_client
from app.llm.fallback_client import DeterministicLLMClient
from app.llm.groq_client import GroqLLMClient
from app.llm.retry import retry_with_backoff


def _ctx(anomaly_count=0, txn_count=10):
    return SummaryContext(
        total_spend_inr=Decimal("1000"),
        total_spend_usd=Decimal("50"),
        top_merchants=[{"merchant": "Amazon", "total_spend": "500"}],
        anomaly_count=anomaly_count,
        transaction_count=txn_count,
        category_breakdown={"Shopping": "1000"},
    )


def test_deterministic_classify_maps_known_merchants():
    client = DeterministicLLMClient()
    items = [
        ClassifyItem(txn_id="1", merchant="Swiggy", amount=Decimal("1"), notes=None),
        ClassifyItem(txn_id="2", merchant="Amazon", amount=Decimal("1"), notes=None),
        ClassifyItem(txn_id="3", merchant="IRCTC", amount=Decimal("1"), notes=None),
        ClassifyItem(txn_id="4", merchant="HDFC ATM", amount=Decimal("1"), notes=None),
        ClassifyItem(txn_id="5", merchant="Unknown Shop", amount=Decimal("1"), notes=None),
    ]
    assert client.classify(items) == ["Food", "Shopping", "Travel", "Cash Withdrawal", "Other"]


def test_deterministic_summary_copies_facts():
    client = DeterministicLLMClient()
    summary = client.summarize(_ctx(anomaly_count=2, txn_count=10))
    assert summary.total_spend_inr == Decimal("1000")
    assert summary.anomaly_count == 2
    assert summary.llm_failed is False
    assert summary.risk_level in {"low", "medium", "high"}


def test_deterministic_risk_levels():
    client = DeterministicLLMClient()
    assert client.summarize(_ctx(anomaly_count=0, txn_count=10)).risk_level == "low"
    assert client.summarize(_ctx(anomaly_count=10, txn_count=20)).risk_level == "high"


def test_retry_retries_then_raises():
    calls = {"n": 0}
    sleeps = []

    def always_fails():
        calls["n"] += 1
        raise ValueError("boom")

    with pytest.raises(ValueError):
        retry_with_backoff(always_fails, max_retries=3, base_delay=1.0, sleep=sleeps.append)

    assert calls["n"] == 4          # 1 initial + 3 retries
    assert sleeps == [1.0, 2.0, 4.0]  # exponential backoff delays


def test_retry_succeeds_before_exhaustion():
    calls = {"n": 0}

    def succeeds_third():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ValueError("boom")
        return "ok"

    assert retry_with_backoff(succeeds_third, max_retries=3, sleep=lambda _s: None) == "ok"
    assert calls["n"] == 3


def test_factory_returns_fallback_without_key():
    settings = Settings(groq_api_key=None)
    assert isinstance(build_llm_client(settings), DeterministicLLMClient)


def test_factory_returns_groq_with_key():
    settings = Settings(groq_api_key="test-key")
    client = build_llm_client(settings)
    assert isinstance(client, GroqLLMClient)
    assert isinstance(client, LLMClient)
