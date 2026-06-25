"""Orchestrates the four pipeline steps in the required order (assignment §5).

``PipelineRunner`` depends only on the four step abstractions and on plain
dataclasses, so it can be exercised end-to-end in a unit test with the
deterministic LLM client and no infrastructure.
"""
from __future__ import annotations

from typing import List, Optional

from app.config import Settings
from app.llm.base import LLMClient
from app.pipeline.anomaly_detector import AnomalyDetector
from app.pipeline.classifier import TransactionClassifier
from app.pipeline.cleaner import DataCleaner
from app.pipeline.summarizer import NarrativeSummarizer
from app.pipeline.types import PipelineResult


class PipelineRunner:
    def __init__(
        self,
        cleaner: DataCleaner,
        detector: AnomalyDetector,
        classifier: TransactionClassifier,
        summarizer: NarrativeSummarizer,
    ):
        self.cleaner = cleaner
        self.detector = detector
        self.classifier = classifier
        self.summarizer = summarizer

    def run(self, rows: List[dict]) -> PipelineResult:
        clean_txns, raw_count, clean_count = self.cleaner.clean(rows)  # (a)
        self.detector.detect(clean_txns)                              # (b)
        self.classifier.classify(clean_txns)                         # (c)
        summary = self.summarizer.summarize(clean_txns)              # (d)
        return PipelineResult(
            clean_txns=clean_txns,
            summary=summary,
            row_count_raw=raw_count,
            row_count_clean=clean_count,
        )


def build_pipeline_runner(settings: Settings, llm_client: Optional[LLMClient] = None) -> PipelineRunner:
    """Compose a runner from settings (and an optional injected LLM client for tests)."""
    from app.llm.factory import build_llm_client

    llm = llm_client or build_llm_client(settings)
    return PipelineRunner(
        cleaner=DataCleaner(),
        detector=AnomalyDetector(settings.domestic_merchant_set, settings.outlier_multiplier),
        classifier=TransactionClassifier(llm, settings.llm_batch_size),
        summarizer=NarrativeSummarizer(llm),
    )
