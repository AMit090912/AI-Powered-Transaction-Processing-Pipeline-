"""Step (b): anomaly detection.

Two independent rules, both of which may flag the same transaction:

1. **Statistical outlier** — amount exceeds ``multiplier`` × the median amount for
   that account.
2. **Currency mismatch** — a USD transaction for a domestic-only merchant.
"""
from __future__ import annotations

import statistics
from collections import defaultdict
from decimal import Decimal
from typing import Iterable, List

from app.pipeline.types import CleanTxn


class AnomalyDetector:
    def __init__(self, domestic_merchants: Iterable[str], multiplier: float = 3.0):
        self.domestic_merchants = {m.strip().lower() for m in domestic_merchants}
        self.multiplier = Decimal(str(multiplier))

    def detect(self, txns: List[CleanTxn]) -> None:
        """Annotate ``txns`` in place with ``is_anomaly`` / ``anomaly_reasons``."""
        self._detect_outliers(txns)
        self._detect_usd_domestic(txns)

    # --- rules -----------------------------------------------------------

    def _detect_outliers(self, txns: List[CleanTxn]) -> None:
        by_account = defaultdict(list)
        for t in txns:
            by_account[t.account_id].append(t)

        for group in by_account.values():
            amounts = [t.amount for t in group]
            if not amounts:
                continue
            median = Decimal(str(statistics.median(amounts)))
            if median <= 0:
                continue
            threshold = median * self.multiplier
            for t in group:
                if t.amount > threshold:
                    self._flag(
                        t,
                        f"Statistical outlier: amount {t.amount} exceeds "
                        f"{self.multiplier}x account median ({median})",
                    )

    def _detect_usd_domestic(self, txns: List[CleanTxn]) -> None:
        for t in txns:
            if t.currency == "USD" and t.merchant.lower() in self.domestic_merchants:
                self._flag(
                    t,
                    f"Currency mismatch: USD used for domestic-only merchant '{t.merchant}'",
                )

    @staticmethod
    def _flag(txn: CleanTxn, reason: str) -> None:
        txn.is_anomaly = True
        txn.anomaly_reasons.append(reason)
