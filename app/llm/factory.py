"""Selects the LLM implementation based on configuration (Strategy pattern).

Adding a new provider means adding one ``LLMClient`` subclass and one branch
here — no pipeline code changes (Open/Closed).
"""
from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMClient
from app.llm.fallback_client import DeterministicLLMClient
from app.llm.groq_client import GroqLLMClient


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.groq_api_key:
        return GroqLLMClient(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            max_retries=settings.llm_max_retries,
            base_delay=settings.llm_base_delay,
        )
    return DeterministicLLMClient()
