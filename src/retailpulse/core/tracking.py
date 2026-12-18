"""Pipeline execution tracking and operational metrics."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps
from time import perf_counter
from typing import Concatenate, ParamSpec, TypeVar
from uuid import uuid4

from retailpulse.core.exceptions import RetailPulseError
from retailpulse.core.logger import get_logger

P = ParamSpec("P")
R = TypeVar("R")


def get_error_metadata(
    error: Exception,
) -> dict[str, str | bool | None]:
    """Return approved operational error metadata."""

    cause = error.__cause__

    if isinstance(error, RetailPulseError):
        return {
            "error_code": error.error_code,
            "retryable": error.retryable,
            "cause_type": (type(cause).__name__ if cause is not None else None),
        }

    return {
        "error_code": "RP-UNEXPECTED-001",
        "retryable": False,
        "cause_type": (type(cause).__name__ if cause is not None else None),
    }


@dataclass(slots=True)
class StageMetrics:
    """Operational metrics for a pipeline stage."""

    records_read: int = 0
    records_written: int = 0
    records_rejected: int = 0

    def validate(self) -> None:
        """Validate record counters."""

        counters = {
            "records_read": self.records_read,
            "records_written": self.records_written,
            "records_rejected": self.records_rejected,
        }

        for name, value in counters.items():
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"{name} must be an integer.")

            if value < 0:
                raise ValueError(f"{name} cannot be negative.")

        if self.records_rejected > self.records_read:
            raise ValueError("Rejected records cannot exceed records read.")

    def to_dict(
        self,
        duration: float,
    ) -> dict[str, int | float | None]:
        """Calculate stage performance metrics."""

        self.validate()

        throughput = self.records_read / duration if duration > 0 else None

        rejection_rate = (
            self.records_rejected / self.records_read * 100
            if self.records_read > 0
            else None
        )

        return {
            "records_read": self.records_read,
            "records_written": self.records_written,
            "records_rejected": self.records_rejected,
            "throughput_rps": (
                round(throughput, 2) if throughput is not None else None
            ),
            "rejection_rate_pct": (
                round(rejection_rate, 6) if rejection_rate is not None else None
            ),
        }


class PipelineTracker:
    """Track one pipeline execution and its processing stages."""

    def __init__(self, pipeline_name: str) -> None:
        if not pipeline_name.strip():
            raise ValueError("Pipeline name cannot be empty.")

        self.pipeline_name = pipeline_name
        self.execution_id = str(uuid4())
        self.logger = get_logger("pipeline")

    def _context(self) -> dict[str, str]:
        """Return common execution metadata."""

        return {
            "execution_id": self.execution_id,
            "pipeline_name": self.pipeline_name,
        }

    @contextmanager
    def execution(self) -> Iterator[None]:
        """Track the complete pipeline lifecycle."""

        start_time = perf_counter()

        self.logger.info(
            "Pipeline started | %s | %s",
            self.pipeline_name,
            self.execution_id,
            extra={
                **self._context(),
                "event": "pipeline_started",
                "status": "RUNNING",
            },
        )

        try:
            yield

        except Exception as error:
            duration = perf_counter() - start_time

            self.logger.exception(
                "Pipeline failed | %s | %s",
                self.pipeline_name,
                self.execution_id,
                extra={
                    **self._context(),
                    **get_error_metadata(error),
                    "event": "pipeline_failed",
                    "status": "FAILED",
                    "duration_seconds": round(duration, 6),
                },
            )

            raise

        else:
            duration = perf_counter() - start_time

            self.logger.info(
                "Pipeline completed | %s | %.4f seconds",
                self.pipeline_name,
                duration,
                extra={
                    **self._context(),
                    "event": "pipeline_completed",
                    "status": "SUCCESS",
                    "duration_seconds": round(duration, 6),
                },
            )

    @contextmanager
    def stage(
        self,
        stage_name: str,
    ) -> Iterator[StageMetrics]:
        """Track an individual pipeline processing stage."""

        if not stage_name.strip():
            raise ValueError("Stage name cannot be empty.")

        metrics = StageMetrics()
        start_time = perf_counter()

        context = {
            **self._context(),
            "stage_name": stage_name,
        }

        self.logger.info(
            "Stage started | %s | %s",
            self.pipeline_name,
            stage_name,
            extra={
                **context,
                "event": "stage_started",
                "status": "RUNNING",
            },
        )

        try:
            yield metrics

            duration = perf_counter() - start_time
            metric_values = metrics.to_dict(duration)

        except Exception as error:
            duration = perf_counter() - start_time

            self.logger.exception(
                "Stage failed | %s | %s",
                self.pipeline_name,
                stage_name,
                extra={
                    **context,
                    **get_error_metadata(error),
                    "event": "stage_failed",
                    "status": "FAILED",
                    "duration_seconds": round(duration, 6),
                },
            )

            raise

        else:
            self.logger.info(
                "Stage completed | %s | %s | %.4f seconds",
                self.pipeline_name,
                stage_name,
                duration,
                extra={
                    **context,
                    **metric_values,
                    "event": "stage_completed",
                    "status": "SUCCESS",
                    "duration_seconds": round(duration, 6),
                },
            )


def track_pipeline(
    pipeline_name: str,
) -> Callable[
    [Callable[Concatenate[PipelineTracker, P], R]],
    Callable[P, R],
]:
    """Decorate a synchronous pipeline with execution tracking."""

    def decorator(
        function: Callable[Concatenate[PipelineTracker, P], R],
    ) -> Callable[P, R]:

        @wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            tracker = PipelineTracker(pipeline_name)

            with tracker.execution():
                return function(tracker, *args, **kwargs)

        return wrapper

    return decorator
