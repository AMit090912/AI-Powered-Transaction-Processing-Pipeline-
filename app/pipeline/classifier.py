"""Step (c): LLM classification of un-categorised transactions.

Only transactions whose source row had a blank category are classified, in
batches (never one call per row). If a batch fails after all retries it is marked
``llm_failed`` and processing continues — the job is never failed (assignment §5e).
"""
from __future__ import annotations

from typing import Iterator, List

from app.llm.base import ClassifyItem, LLMClient, LLMError
from app.pipeline.types import CleanTxn


class TransactionClassifier:
    def __init__(self, llm: LLMClient, batch_size: int = 20):
        self.llm = llm
        self.batch_size = max(1, batch_size)

    def classify(self, txns: List[CleanTxn]) -> None:
        targets = [t for t in txns if t.original_category_blank]
        for batch in self._batches(targets):
            self._classify_batch(batch)

    def _batches(self, items: List[CleanTxn]) -> Iterator[List[CleanTxn]]:
        for i in range(0, len(items), self.batch_size):
            yield items[i : i + self.batch_size]

    def _classify_batch(self, batch: List[CleanTxn]) -> None:
        items = [
            ClassifyItem(txn_id=t.txn_id, merchant=t.merchant, amount=t.amount, notes=t.notes)
            for t in batch
        ]
        try:
            categories = self.llm.classify(items)
        except LLMError:
            for t in batch:
                t.llm_failed = True
            return
        for t, category in zip(batch, categories):
            t.llm_category = category
            t.llm_raw_response = category
