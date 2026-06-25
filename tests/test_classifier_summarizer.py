"""Unit tests for classifier (step c) and summarizer (step d), incl. failure paths."""
from decimal import Decimal

from app.llm.base import ClassifyItem, LLMClient, LLMError, SummaryContext
from app.llm.fallback_client import DeterministicLLMClient
from app.pipeline.classifier import TransactionClassifier
from app.pipeline.summarizer import NarrativeSummarizer
from app.pipeline.types import CleanTxn, NarrativeSummary


def _txn(merchant="Amazon", blank=True, currency="INR", amount="100"):
    return CleanTxn(
        txn_id="T", date=None, merchant=merchant, amount=Decimal(amount),
        currency=currency, status="SUCCESS",
        category="Uncategorised" if blank else "Shopping",
        account_id="ACC1", notes=None, original_category_blank=blank,
    )


class _FailingLLM(LLMClient):
    def classify(self, items):
        raise LLMError("simulated failure")

    def summarize(self, ctx):
        raise LLMError("simulated failure")


def test_classifier_only_classifies_blank_categories():
    txns = [_txn(merchant="Swiggy", blank=True), _txn(merchant="Amazon", blank=False)]
    TransactionClassifier(DeterministicLLMClient(), batch_size=20).classify(txns)
    assert txns[0].llm_category == "Food"
    assert txns[1].llm_category is None  # had a category, skipped


def test_classifier_marks_batch_failed_and_continues():
    txns = [_txn(blank=True), _txn(blank=True)]
    TransactionClassifier(_FailingLLM(), batch_size=20).classify(txns)
    assert all(t.llm_failed for t in txns)
    assert all(t.llm_category is None for t in txns)


def test_classifier_batches_respect_size():
    captured = []

    class _CountingLLM(LLMClient):
        def classify(self, items):
            captured.append(len(items))
            return ["Other"] * len(items)

        def summarize(self, ctx):  # pragma: no cover
            raise NotImplementedError

    txns = [_txn(blank=True) for _ in range(5)]
    TransactionClassifier(_CountingLLM(), batch_size=2).classify(txns)
    assert captured == [2, 2, 1]  # three batches


def test_summarizer_returns_narrative_summary():
    txns = [_txn(currency="INR", amount="100"), _txn(currency="USD", amount="50")]
    summary = NarrativeSummarizer(DeterministicLLMClient()).summarize(txns)
    assert isinstance(summary, NarrativeSummary)
    assert summary.total_spend_inr == Decimal("100")
    assert summary.total_spend_usd == Decimal("50")
    assert summary.llm_failed is False


def test_summarizer_falls_back_on_failure():
    txns = [_txn(amount="100")]
    summary = NarrativeSummarizer(_FailingLLM()).summarize(txns)
    assert summary.llm_failed is True             # signalled
    assert summary.total_spend_inr == Decimal("100")  # still produced accurate stats
