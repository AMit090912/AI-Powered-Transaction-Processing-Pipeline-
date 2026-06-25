"""Application configuration, loaded from environment variables (12-factor).

A single ``Settings`` object is the only place that reads the environment, so the
rest of the code depends on a typed config object rather than ``os.environ`` —
this keeps configuration concerns in one place (SRP) and makes tests trivial to
parameterise.
"""
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Infrastructure ---
    database_url: str = "postgresql+psycopg2://postgres:postgres@postgres:5432/transactions"
    redis_url: str = "redis://redis:6379/0"
    upload_dir: str = "/data/uploads"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # --- LLM ---
    groq_api_key: Optional[str] = None
    groq_model: str = "qwen/qwen3-32b"
    llm_batch_size: int = 20
    llm_max_retries: int = 3
    llm_base_delay: float = 1.0

    # --- Anomaly detection ---
    outlier_multiplier: float = 3.0
    domestic_merchants: str = "swiggy,ola,irctc,zomato,jio recharge,bookmyshow,hdfc atm"

    # --- Celery (overridden to True in tests for synchronous execution) ---
    celery_task_always_eager: bool = False

    @property
    def domestic_merchant_set(self) -> set:
        """Normalised (lower-cased, trimmed) set of domestic-only merchant names."""
        return {m.strip().lower() for m in self.domestic_merchants.split(",") if m.strip()}


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton ``Settings`` instance."""
    return Settings()
