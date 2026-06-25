"""Groq-backed LLM implementation (free tier, OpenAI-compatible).

Uses JSON mode plus ``reasoning_format="hidden"`` because the default model
(``qwen/qwen3-32b``) is a reasoning model; a defensive ``<think>`` strip and a
JSON-substring extraction guard against any stray reasoning text. Every network
call is wrapped in exponential-backoff retry; exhaustion raises ``LLMError`` so
the caller can mark the batch ``llm_failed`` and continue.
"""
from __future__ import annotations

import json
import re
from typing import List

from app.domain.constants import VALID_CATEGORIES
from app.llm.base import ClassifyItem, LLMClient, LLMError, SummaryContext
from app.llm.retry import retry_with_backoff
from app.pipeline.types import NarrativeSummary

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)

_CLASSIFY_SYSTEM = (
    "You are a financial transaction classifier. Assign each transaction exactly one "
    "category from this list: " + ", ".join(VALID_CATEGORIES) + ". "
    "Respond ONLY with a JSON object of the form "
    '{"classifications": ["Category1", "Category2", ...]} '
    "with one entry per transaction, in the same order you received them."
)

_SUMMARY_SYSTEM = (
    "You are a financial analyst. You are given pre-computed facts about a batch of "
    "transactions. Respond ONLY with a JSON object of the form "
    '{"narrative": "<2-3 sentence spending summary>", "risk_level": "low|medium|high"}. '
    "Base risk_level on the proportion and size of anomalies."
)


class GroqLLMClient(LLMClient):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, base_delay: float = 1.0):
        from groq import Groq  # imported lazily so the dep is only needed when used

        self._client = Groq(api_key=api_key)
        self.model = model
        self.max_retries = max_retries
        self.base_delay = base_delay

    def classify(self, items: List[ClassifyItem]) -> List[str]:
        payload = [
            {"index": i, "merchant": it.merchant, "amount": str(it.amount), "notes": it.notes or ""}
            for i, it in enumerate(items)
        ]
        content = self._call(_CLASSIFY_SYSTEM, json.dumps({"transactions": payload}))
        data = self._parse_json(content)
        raw = data.get("classifications", [])
        result: List[str] = []
        for i in range(len(items)):
            cat = raw[i] if i < len(raw) else "Other"
            result.append(cat if cat in VALID_CATEGORIES else "Other")
        return result

    def summarize(self, ctx: SummaryContext) -> NarrativeSummary:
        facts = {
            "total_spend_inr": str(ctx.total_spend_inr),
            "total_spend_usd": str(ctx.total_spend_usd),
            "top_merchants": ctx.top_merchants,
            "anomaly_count": ctx.anomaly_count,
            "transaction_count": ctx.transaction_count,
            "category_breakdown": ctx.category_breakdown,
        }
        content = self._call(_SUMMARY_SYSTEM, json.dumps(facts))
        data = self._parse_json(content)
        return NarrativeSummary(
            total_spend_inr=ctx.total_spend_inr,
            total_spend_usd=ctx.total_spend_usd,
            top_merchants=ctx.top_merchants,
            anomaly_count=ctx.anomaly_count,
            narrative=str(data.get("narrative", "")).strip(),
            risk_level=str(data.get("risk_level", "low")).strip().lower() or "low",
            llm_failed=False,
        )

    # --- internals -------------------------------------------------------

    def _call(self, system: str, user: str) -> str:
        def _do() -> str:
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
                reasoning_format="hidden",
                temperature=0.2,
            )
            return resp.choices[0].message.content or ""

        try:
            return retry_with_backoff(
                _do, max_retries=self.max_retries, base_delay=self.base_delay
            )
        except Exception as exc:  # network, rate-limit, bad-response, ...
            raise LLMError(str(exc)) from exc

    def _parse_json(self, content: str) -> dict:
        cleaned = _THINK_RE.sub("", content or "").strip()
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMError(f"Invalid JSON from LLM: {exc}") from exc
