"""Unit tests for AnomalyDetector (step b)."""
from decimal import Decimal

from app.pipeline.anomaly_detector import AnomalyDetector
from app.pipeline.types import CleanTxn


def _txn(amount, merchant="Amazon", currency="INR", account="ACC1"):
    return CleanTxn(
        txn_id="T", date=None, merchant=merchant, amount=Decimal(str(amount)),
        currency=currency, status="SUCCESS", category="Shopping",
        account_id=account, notes=None,
    )


def test_statistical_outlier_flagged():
    detector = AnomalyDetector(domestic_merchants=set(), multiplier=3.0)
    txns = [_txn(100), _txn(100), _txn(100), _txn(1000)]  # median 100, 3x = 300
    detector.detect(txns)
    assert txns[-1].is_anomaly is True
    assert any("outlier" in r.lower() for r in txns[-1].anomaly_reasons)
    assert txns[0].is_anomaly is False


def test_outlier_is_per_account():
    detector = AnomalyDetector(domestic_merchants=set(), multiplier=3.0)
    a = [_txn(100, account="A"), _txn(100, account="A"), _txn(100, account="A")]
    b = [_txn(5000, account="B")]  # alone in its account -> median == itself, not an outlier
    detector.detect(a + b)
    assert all(not t.is_anomaly for t in a)
    assert b[0].is_anomaly is False


def test_usd_domestic_merchant_flagged():
    detector = AnomalyDetector(domestic_merchants={"swiggy"}, multiplier=3.0)
    txns = [_txn(100, merchant="Swiggy", currency="USD")]
    detector.detect(txns)
    assert txns[0].is_anomaly is True
    assert any("domestic" in r.lower() for r in txns[0].anomaly_reasons)


def test_inr_domestic_merchant_not_flagged():
    detector = AnomalyDetector(domestic_merchants={"swiggy"}, multiplier=3.0)
    txns = [_txn(100, merchant="Swiggy", currency="INR")]
    detector.detect(txns)
    assert txns[0].is_anomaly is False


def test_both_reasons_combine():
    detector = AnomalyDetector(domestic_merchants={"swiggy"}, multiplier=3.0)
    txns = [
        _txn(100, merchant="Swiggy", currency="USD", account="A"),
        _txn(100, merchant="Swiggy", currency="USD", account="A"),
        _txn(100, merchant="Swiggy", currency="USD", account="A"),
        _txn(1000, merchant="Swiggy", currency="USD", account="A"),
    ]
    detector.detect(txns)
    big = txns[-1]
    assert big.is_anomaly is True
    assert len(big.anomaly_reasons) == 2  # outlier + currency mismatch
