"""Bounded retry utilities with exponential backoff and jitter."""

import random
import time
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar

from retailpulse.core.config import RetryConfig, get_config
from retailpulse.core.exceptions import RetailPulseError
from retailpulse.core.logger import get_logger

P = ParamSpec("P")
R = TypeVar("R")


def calculate_backoff(
    attempt: int,
    policy: RetryConfig,
    *,
    random_fn: Callable[[float, float], float] = random.uniform,
) -> float:
    """Calculate the delay following a failed attempt."""

    if isinstance(attempt, bool) or not isinstance(attempt, int):
        raise TypeError("Attempt must be an integer.")

    if attempt < 1 or attempt > policy.max_attempts:
        raise ValueError("Attempt must be within the configured attempt limit.")

    delay = min(
        policy.max_delay_seconds,
        policy.initial_delay_seconds * policy.backoff_multiplier ** (attempt - 1),
    )

    if policy.jitter_enabled:
        return random_fn(0.0, delay)

    return delay


def retry(
    *,
    safe_to_repeat: bool = False,
    policy: RetryConfig | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    random_fn: Callable[[float, float], float] = random.uniform,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Retry explicitly safe synchronous operations."""

    if not isinstance(safe_to_repeat, bool):
        raise TypeError("safe_to_repeat must be a boolean.")

    def decorator(
        function: Callable[P, R],
    ) -> Callable[P, R]:

        @wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:

            retry_policy = policy if policy is not None else get_config().retry

            logger = get_logger("retry")

            operation = function.__qualname__

            for attempt in range(
                1,
                retry_policy.max_attempts + 1,
            ):
                try:
                    result = function(*args, **kwargs)

                except RetailPulseError as error:
                    metadata = {
                        "operation": operation,
                        "attempt": attempt,
                        "max_attempts": retry_policy.max_attempts,
                        "error_code": error.error_code,
                        "retryable": error.retryable,
                    }

                    if not error.retryable or not safe_to_repeat:
                        logger.warning(
                            "Retry skipped for %s",
                            operation,
                            extra={
                                **metadata,
                                "event": "retry_skipped",
                                "status": "FAILED",
                            },
                        )

                        raise

                    if attempt >= retry_policy.max_attempts:
                        logger.error(
                            "Retry attempts exhausted for %s",
                            operation,
                            extra={
                                **metadata,
                                "event": "retry_exhausted",
                                "status": "FAILED",
                            },
                        )

                        raise

                    delay = calculate_backoff(
                        attempt,
                        retry_policy,
                        random_fn=random_fn,
                    )

                    logger.warning(
                        (
                            "Operation %s failed on attempt "
                            "%s/%s. Retrying in %.3f seconds."
                        ),
                        operation,
                        attempt,
                        retry_policy.max_attempts,
                        delay,
                        extra={
                            **metadata,
                            "event": "retry_scheduled",
                            "status": "RETRYING",
                            "retry_delay_seconds": round(
                                delay,
                                6,
                            ),
                        },
                    )

                    sleep_fn(delay)

                else:
                    if attempt > 1:
                        logger.info(
                            "Operation %s recovered on attempt %s.",
                            operation,
                            attempt,
                            extra={
                                "event": "retry_recovered",
                                "operation": operation,
                                "attempt": attempt,
                                "max_attempts": retry_policy.max_attempts,
                                "status": "SUCCESS",
                            },
                        )

                    return result

            raise RuntimeError("Retry loop ended unexpectedly.")

        return wrapper

    return decorator
