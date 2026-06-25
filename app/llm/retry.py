"""Exponential-backoff retry helper (assignment §5e).

``max_retries`` counts *retries after the first attempt*, so the function is
called up to ``max_retries + 1`` times. The ``sleep`` dependency is injected so
tests can run without real delays.
"""
from __future__ import annotations

import time
from typing import Callable, Tuple, Type, TypeVar

T = TypeVar("T")


def retry_with_backoff(
    fn: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
    exceptions: Tuple[Type[BaseException], ...] = (Exception,),
) -> T:
    last_exc: BaseException
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except exceptions as exc:
            last_exc = exc
            if attempt < max_retries:
                sleep(base_delay * (2 ** attempt))  # 1x, 2x, 4x, ...
    raise last_exc
