"""Shared pytest fixtures for RetailPulse AI."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from retailpulse.core import logger as logs


@pytest.fixture(autouse=True)
def isolate_application_logging(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Isolate application logging for each test."""

    application_logger = logging.getLogger(logs.LOGGER_NAME)

    original_handlers = list(application_logger.handlers)
    original_level = application_logger.level
    original_propagate = application_logger.propagate

    for handler in original_handlers:
        application_logger.removeHandler(handler)

    monkeypatch.setattr(logs, "LOGS_DIR", tmp_path)
    monkeypatch.setattr(logs, "_CONFIGURED_PID", None)

    try:
        yield

    finally:
        for handler in list(application_logger.handlers):
            application_logger.removeHandler(handler)
            handler.close()

        application_logger.setLevel(original_level)
        application_logger.propagate = original_propagate

        for handler in original_handlers:
            application_logger.addHandler(handler)
