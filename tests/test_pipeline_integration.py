"""Integration test: run the whole pipeline on the real sample CSV.

Uses the deterministic LLM client (no network), so the asserted figures are
stable and verifiable from the data itself.
"""
from app.config import get_settings
from app.llm.fallback_client import DeterministicLLMClient
from app.pipeline.runner import build_pipeline_runner


def test_full_pipeline_on_sample_csv(sample_rows):
    runner = build_pipeline_runner(get_settings(), llm_client=DeterministicLLMClient())
    result = runner.run(sample_rows)

    # 95 raw rows; 10 exact-duplicate rows removed -> 85 clean rows.
    assert result.row_count_raw == 95
    assert result.row_count_clean == 85
    assert len(result.clean_txns) == 85

    # 5 huge statistical outliers + 5 USD-for-domestic-merchant rows.
    anomaly_count = sum(1 for t in result.clean_txns if t.is_anomaly)
    assert anomaly_count == 10
    assert result.summary.anomaly_count == 10

    # Every transaction ends with a usable, valid effective category.
    valid = {
        "Food", "Shopping", "Travel", "Transport", "Utilities",
        "Cash Withdrawal", "Entertainment", "Other",
    }
    for t in result.clean_txns:
        assert t.effective_category, f"missing category for {t.txn_id}"
        assert t.effective_category in valid

    # Originally-blank categories were classified by the (deterministic) LLM.
    classified = [t for t in result.clean_txns if t.original_category_blank]
    assert classified, "expected some originally-blank categories in the sample"
    assert all(t.llm_category for t in classified)

    # Summary sanity.
    assert result.summary.risk_level in {"low", "medium", "high"}
    assert result.summary.total_spend_inr > 0
    assert len(result.summary.top_merchants) == 3
