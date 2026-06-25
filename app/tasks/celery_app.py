"""Celery application.

Started in Docker with::

    celery -A app.tasks.celery_app:celery_app worker

The worker creates the DB schema once it is ready (so a fresh ``docker compose
up`` needs no migration step), and the task module is imported at the bottom so
the task is registered when the worker loads this module.
"""
from __future__ import annotations

import logging

from celery import Celery
from celery.signals import worker_ready

from app.config import get_settings

logger = logging.getLogger(__name__)
_settings = get_settings()

celery_app = Celery(
    "transactions",
    broker=_settings.redis_url,
    backend=_settings.redis_url,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_acks_late=True,  # redeliver if a worker dies mid-task
    worker_prefetch_multiplier=1,
    task_always_eager=_settings.celery_task_always_eager,
    task_eager_propagates=_settings.celery_task_always_eager,
)


@worker_ready.connect
def _ensure_schema(**_kwargs) -> None:
    """Create tables when the worker process is ready (idempotent)."""
    from app.database import init_db

    try:
        init_db()
    except Exception:  # pragma: no cover - defensive (API may create first)
        logger.exception("Worker schema initialisation failed")


# Register the task with this app instance.
from app.tasks import process_job  # noqa: E402,F401
