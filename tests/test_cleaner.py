"""Unit tests for DataCleaner (step a)."""
from datetime import date
from decimal import Decimal

from app.domain.constants import UNCATEGORISED
from app.pipeline.cleaner import DataCleaner


def _row(**overrides):
    base = {
        "txn_id": "TXN1", "date": "04-09-2024", "merchant": "Flipkart",
        "amount": "100.50", "currency": "INR", "status": "SUCCESS",
        "category": "Shopping", "account_id": "ACC1", "notes": "",
    }
    base.update(overrides)
    return base


def test_parses_dd_mm_yyyy():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(date="04-09-2024")])
    assert txn.date == date(2024, 9, 4)


def test_parses_yyyy_slash_mm_dd():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(date="2024/02/05")])
    assert txn.date == date(2024, 2, 5)


def test_parses_iso_yyyy_dash_mm_dd():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(date="2024-07-15")])
    assert txn.date == date(2024, 7, 15)


def test_strips_dollar_and_commas_from_amount():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(amount="$11,325.79")])
    assert txn.amount == Decimal("11325.79")


def test_uppercases_status_and_currency():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(status="success", currency="inr")])
    assert txn.status == "SUCCESS"
    assert txn.currency == "INR"


def test_blank_category_filled_and_flagged():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(category="")])
    assert txn.category == UNCATEGORISED
    assert txn.original_category_blank is True


def test_present_category_not_flagged():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(category="Food")])
    assert txn.category == "Food"
    assert txn.original_category_blank is False


def test_removes_exact_duplicate_rows():
    cleaner = DataCleaner()
    rows = [_row(txn_id="TXN9"), _row(txn_id="TXN9")]
    cleaned, raw_count, clean_count = cleaner.clean(rows)
    assert raw_count == 2
    assert clean_count == 1
    assert len(cleaned) == 1


def test_unparseable_date_becomes_none():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(date="not-a-date")])
    assert txn.date is None


def test_blank_txn_id_becomes_none():
    cleaner = DataCleaner()
    (txn,), _, _ = cleaner.clean([_row(txn_id="")])
    assert txn.txn_id is None
