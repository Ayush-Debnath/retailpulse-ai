"""Automated tests for logging security and file rotation."""

import json
import logging
from uuid import uuid4

import pytest

from retailpulse.core import logger as logs


@pytest.fixture
def isolated_logger():
    """Provide an independent logger for each test."""

    logger = logging.getLogger(f"retailpulse_test.{uuid4().hex}")

    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    try:
        yield logger

    finally:
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()


@pytest.fixture
def file_handler(tmp_path, monkeypatch):
    """Create an isolated rotating log handler."""

    monkeypatch.setattr(
        logs,
        "LOGS_DIR",
        tmp_path,
    )

    handler = logs.create_file_handler(
        environment="testing",
        max_file_size_mb=1,
        backup_count=2,
    )

    try:
        yield handler

    finally:
        handler.close()


@pytest.mark.parametrize(
    "label",
    [
        "password=",
        "Bearer ",
        "api_key=",
        "postgresql://",
    ],
)
@pytest.mark.parametrize(
    "console_first",
    [True, False],
)
def test_safe_failure(
    label,
    console_first,
    file_handler,
    tmp_path,
    capsys,
    isolated_logger,
):
    """Verify sensitive messages and exception details are protected."""

    logger = isolated_logger

    handlers = [
        logs.create_console_handler(),
        file_handler,
    ]

    ordered_handlers = handlers if console_first else reversed(handlers)

    for handler in ordered_handlers:
        logger.addHandler(handler)

    try:
        raise ValueError("private-detail")

    except ValueError:
        logger.exception(
            "Failed %s%s",
            label,
            "fake-credential",
        )

    console_output = capsys.readouterr().out

    log_file = next(tmp_path.glob("*.log"))

    file_output = log_file.read_text(encoding="utf-8")

    for output in (console_output, file_output):
        assert "[REDACTED]" in output
        assert "fake-credential" not in output
        assert "private-detail" not in output
        assert "test_safe_failure" in output

    record = json.loads(file_output)

    assert record["exception_type"] == "ValueError"


def test_rotation(
    file_handler,
    tmp_path,
    isolated_logger,
):
    """Verify actual rollover and backup retention."""

    file_handler.maxBytes = 1

    logger = isolated_logger

    logger.addHandler(file_handler)

    for index in range(6):
        logger.info("batch %s", index)

    file_handler.flush()

    files = sorted(tmp_path.glob("*.log*"))

    assert len(files) == 3

    messages = [
        json.loads(path.read_text(encoding="utf-8"))["message"] for path in files
    ]

    assert messages == [
        "batch 5",
        "batch 4",
        "batch 3",
    ]


def test_normal_message_preserved(
    file_handler,
    tmp_path,
    capsys,
    isolated_logger,
):
    """Verify that ordinary log messages remain unchanged."""

    logger = isolated_logger
    logger.addHandler(logs.create_console_handler())
    logger.addHandler(file_handler)

    message = "Successfully processed 50000 sales records."
    logger.info(message)

    file_handler.flush()

    console_output = capsys.readouterr().out
    log_file = next(tmp_path.glob("*.log"))
    file_output = log_file.read_text(encoding="utf-8")

    assert message in console_output
    assert "[REDACTED]" not in console_output

    record = json.loads(file_output)
    assert record["message"] == message
    assert record["level"] == "INFO"
    assert "[REDACTED]" not in file_output
