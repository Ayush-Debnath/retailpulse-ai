"""Centralised logging configuration for RetailPulse AI."""

import json
import logging
import os
import re
import sys
import time
import traceback
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from threading import RLock

from retailpulse.core.config import get_config, get_settings
from retailpulse.core.paths import LOGS_DIR

LOGGER_NAME = "retailpulse"

_LOGGING_LOCK = RLock()
_CONFIGURED_PID: int | None = None

SENSITIVE_PATTERN = re.compile(
    r"password|passwd|pwd|secret|token|api[-_ ]?key|"
    r"authorization|bearer|database_url|dsn|"
    r"[a-z][a-z0-9+.-]*://",
    re.IGNORECASE,
)


class UTCFormatter(logging.Formatter):
    """Format console log timestamps in UTC."""

    converter = time.gmtime


class SafeLogFilter(logging.Filter):
    """Redact recognised secrets and sanitise exception details."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Sanitise an application log record before formatting."""

        message = record.getMessage()

        if SENSITIVE_PATTERN.search(message):
            record.msg = "[REDACTED]"
        else:
            record.msg = message

        record.args = ()

        for key in ("pipeline_name", "stage_name"):
            value = getattr(record, key, None)

            if isinstance(value, str) and SENSITIVE_PATTERN.search(value):
                setattr(record, key, "[REDACTED]")

        if record.exc_info:
            exception_type, _, tb = record.exc_info

            record.exception_type = (
                exception_type.__name__ if exception_type else "Unknown"
            )

            frames = []

            if tb is not None:
                for frame, line_number in traceback.walk_tb(tb):
                    filename = Path(frame.f_code.co_filename).name
                    function_name = frame.f_code.co_name

                    frames.append(f"{filename}:{line_number} in {function_name}")

            record.exc_text = "\n".join([record.exception_type, *frames])

            record.exc_info = None

        record.stack_info = None

        return True


class JSONFormatter(logging.Formatter):
    """Convert application log records into structured JSON."""

    EXTRA_FIELDS = (
        "event",
        "execution_id",
        "pipeline_name",
        "stage_name",
        "status",
        "duration_seconds",
        "records_read",
        "records_written",
        "records_rejected",
        "throughput_rps",
        "rejection_rate_pct",
        "error_code",
        "retryable",
        "cause_type",
        "operation",
        "attempt",
        "max_attempts",
        "retry_delay_seconds",
    )

    def __init__(self, environment: str) -> None:
        super().__init__()
        self.environment = environment

    def format(self, record: logging.LogRecord) -> str:
        """Return a structured JSON log entry."""

        log_entry = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=UTC,
            ).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "environment": self.environment,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "process_id": record.process,
        }

        for field in self.EXTRA_FIELDS:
            if hasattr(record, field):
                log_entry[field] = getattr(record, field)

        if record.exc_text:
            log_entry["exception"] = record.exc_text

            log_entry["exception_type"] = getattr(
                record,
                "exception_type",
                "Unknown",
            )

        return json.dumps(
            log_entry,
            ensure_ascii=False,
            allow_nan=False,
        )


def create_console_handler() -> logging.StreamHandler:
    """Create a sanitised human-readable console handler."""

    handler = logging.StreamHandler(sys.stdout)

    formatter = UTCFormatter(
        fmt=("%(asctime)sZ | %(levelname)-8s | %(name)s | %(message)s"),
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    handler.setFormatter(formatter)
    handler.addFilter(SafeLogFilter())

    return handler


def create_file_handler(
    environment: str,
    max_file_size_mb: int,
    backup_count: int,
) -> RotatingFileHandler:
    """Create a sanitised rotating JSON file handler."""

    LOGS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    log_file = LOGS_DIR / f"retailpulse-{os.getpid()}.log"

    handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=max_file_size_mb * 1024 * 1024,
        backupCount=backup_count,
        encoding="utf-8",
        delay=True,
    )

    handler.setFormatter(JSONFormatter(environment=environment))

    handler.addFilter(SafeLogFilter())

    return handler


def configure_logging() -> None:
    """Configure application logging once per process."""

    global _CONFIGURED_PID

    current_pid = os.getpid()

    with _LOGGING_LOCK:
        if current_pid == _CONFIGURED_PID:
            return

        settings = get_settings()
        config = get_config()

        logger = logging.getLogger(LOGGER_NAME)

        logger.setLevel(settings.log_level)
        logger.propagate = False

        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()

        console_handler = create_console_handler()
        logger.addHandler(console_handler)

        if config.logging.file_enabled:
            file_handler = create_file_handler(
                environment=settings.environment,
                max_file_size_mb=config.logging.max_file_size_mb,
                backup_count=config.logging.backup_count,
            )

            logger.addHandler(file_handler)

        _CONFIGURED_PID = current_pid


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a logger within the RetailPulse namespace."""

    configure_logging()

    if not name or name == LOGGER_NAME:
        return logging.getLogger(LOGGER_NAME)

    if name.startswith(f"{LOGGER_NAME}."):
        return logging.getLogger(name)

    return logging.getLogger(f"{LOGGER_NAME}.{name}")
