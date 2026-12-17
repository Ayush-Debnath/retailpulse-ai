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


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    """Assign test categories according to the test directory."""

    tests_root = config.rootpath / "tests"

    for item in items:
        if not item.path.is_relative_to(tests_root):
            continue

        relative_path = item.path.relative_to(tests_root)

        if not relative_path.parts:
            continue

        category = relative_path.parts[0]

        if category == "unit":
            item.add_marker(pytest.mark.unit)

        elif category == "integration":
            item.add_marker(pytest.mark.integration)
