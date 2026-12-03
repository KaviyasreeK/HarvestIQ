from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import logging
import os
import time
from typing import Iterator, Optional


request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
request_start_var: ContextVar[float] = ContextVar("request_start", default=0.0)


def set_request_context(request_id: str) -> None:
    request_id_var.set(request_id)
    request_start_var.set(time.perf_counter())


def current_request_id() -> str:
    return request_id_var.get()


def request_elapsed_seconds() -> float:
    start = request_start_var.get()
    if start <= 0:
        return 0.0
    return time.perf_counter() - start


@contextmanager
def timed_step(name: str, logger: logging.Logger, **fields) -> Iterator[None]:
    start = time.perf_counter()
    try:
        yield
    finally:
        if os.getenv("ENABLE_TIMING_LOGS", "false").lower() != "true":
            return
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        extra = " ".join(f"{key}={value}" for key, value in fields.items())
        logger.info(
            "timing step=%s request_id=%s duration_ms=%s elapsed_ms=%s %s",
            name,
            current_request_id(),
            duration_ms,
            round(request_elapsed_seconds() * 1000, 2),
            extra,
        )


def should_skip_live_io(max_elapsed_seconds: Optional[float] = None) -> bool:
    if max_elapsed_seconds is None:
        max_elapsed_seconds = 6.0
    return request_elapsed_seconds() >= max_elapsed_seconds
