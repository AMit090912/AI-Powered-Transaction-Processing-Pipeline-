"""Unit tests for CsvValidator."""
import pytest

from app.services.csv_validator import CsvValidationError, CsvValidator

_HEADER = "txn_id,date,merchant,amount,currency,status,category,account_id,notes"
_GOOD = (_HEADER + "\nTXN1,04-09-2024,Flipkart,100,INR,SUCCESS,Shopping,ACC1,\n").encode()


def test_accepts_valid_csv_and_counts_rows():
    validator = CsvValidator(max_bytes=10_000)
    assert validator.validate("transactions.csv", _GOOD) == 1


def test_rejects_non_csv_extension():
    with pytest.raises(CsvValidationError):
        CsvValidator(max_bytes=10_000).validate("data.txt", _GOOD)


def test_rejects_empty_file():
    with pytest.raises(CsvValidationError):
        CsvValidator(max_bytes=10_000).validate("a.csv", b"")


def test_rejects_oversize_file():
    with pytest.raises(CsvValidationError):
        CsvValidator(max_bytes=5).validate("a.csv", _GOOD)


def test_rejects_missing_columns():
    bad = b"txn_id,date,merchant\nTXN1,04-09-2024,Flipkart\n"
    with pytest.raises(CsvValidationError):
        CsvValidator(max_bytes=10_000).validate("a.csv", bad)


def test_rejects_header_only():
    with pytest.raises(CsvValidationError):
        CsvValidator(max_bytes=10_000).validate("a.csv", (_HEADER + "\n").encode())
