"""Retry and error-handling utilities for agent execution and validation."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryExhaustedError(RuntimeError):
    """Raised when all retry attempts fail without producing a valid result."""

    def __init__(self, message: str, last_error: Exception | None = None) -> None:
        super().__init__(message)
        self.last_error = last_error


def execute_with_retry(
    operation: Callable[[], T],
    *,
    max_retries: int = 2,
    backoff_seconds: float = 0.0,
    retry_exceptions: tuple[type[Exception], ...] = (Exception,),
    validator: Callable[[T], bool] | None = None,
    operation_name: str = "operation",
) -> T:
    """Execute ``operation`` with bounded retries on exceptions or invalid outputs.

    Never silently fabricates or replaces failed outputs with successful values.
    """
    if max_retries < 0:
        raise ValueError(f"max_retries must be >= 0, got {max_retries}.")

    last_exc: Exception | None = None
    total_attempts = max_retries + 1

    for attempt in range(1, total_attempts + 1):
        try:
            result = operation()
            if validator is not None and not validator(result):
                raise ValueError(
                    f"{operation_name} returned a result that failed validation check."
                )
            if attempt > 1:
                logger.info(
                    "%s succeeded on attempt %d/%d.",
                    operation_name,
                    attempt,
                    total_attempts,
                )
            return result
        except retry_exceptions as exc:
            last_exc = exc
            logger.warning(
                "%s failed on attempt %d/%d: %s",
                operation_name,
                attempt,
                total_attempts,
                exc,
            )
            if attempt < total_attempts and backoff_seconds > 0:
                time.sleep(backoff_seconds)

    raise RetryExhaustedError(
        f"{operation_name} failed after {total_attempts} attempt(s): {last_exc}",
        last_error=last_exc,
    )
