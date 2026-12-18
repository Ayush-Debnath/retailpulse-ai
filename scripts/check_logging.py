"""Validate RetailPulse AI logging functionality."""

import json
import logging
import os
from logging.handlers import RotatingFileHandler

from retailpulse.core.config import get_config, get_settings
from retailpulse.core.logger import get_logger
from retailpulse.core.paths import LOGS_DIR


def main() -> None:
    """Run logging smoke tests."""

    config = get_config()
    settings = get_settings()

    logger = get_logger("logging_check")

    ingestion_logger = get_logger("ingestion")
    forecasting_logger = get_logger("forecasting")
    inventory_logger = get_logger("inventory")

    print("=" * 60)
    print("RETAILPULSE AI - LOGGING CHECK")
    print("=" * 60)

    print(f"\nEnvironment: {settings.environment}")
    print(f"Log level: {settings.log_level}")
    print(f"Process ID: {os.getpid()}")
    print(f"File logging: {config.logging.file_enabled}")

    print("\n[LOG LEVEL TEST]\n")

    logger.debug("Debug message for development diagnostics.")
    logger.info("Logging framework initialized successfully.")
    logger.warning("Simulated missing product prices.")
    logger.error("Simulated feature engineering failure.")
    logger.critical("Simulated forecasting service outage.")

    print("\n[MODULE LOGGER TEST]\n")

    ingestion_logger.info(
        "Simulated ingestion of %s sales records.",
        50000,
    )

    forecasting_logger.info(
        "Forecast horizon configured for %s days.",
        config.forecasting.horizon_days,
    )

    inventory_logger.info(
        "Target service level configured at %.2f.",
        config.inventory.target_service_level,
    )

    print("\n[DUPLICATE HANDLER TEST]\n")

    logger_a = get_logger("duplicate_test")
    logger_b = get_logger("duplicate_test")

    if logger_a is not logger_b:
        raise AssertionError("Logger instances do not match.")

    logger_a.info("This message should appear exactly once.")

    parent_logger = logging.getLogger("retailpulse")

    expected_handlers = 2 if config.logging.file_enabled else 1

    if len(parent_logger.handlers) != expected_handlers:
        raise AssertionError("Unexpected number of logging handlers.")

    print(f"Handler count: {len(parent_logger.handlers)}")

    if config.logging.file_enabled:
        print("\n[FILE HANDLER TEST]\n")

        file_handlers = [
            handler
            for handler in parent_logger.handlers
            if isinstance(handler, RotatingFileHandler)
        ]

        if len(file_handlers) != 1:
            raise AssertionError("Expected exactly one rotating file handler.")

        file_handler = file_handlers[0]
        file_handler.flush()

        log_file = LOGS_DIR / f"retailpulse-{os.getpid()}.log"

        if not log_file.exists():
            raise FileNotFoundError(f"Log file was not created: {log_file}")

        with log_file.open("r", encoding="utf-8") as file:
            records = [json.loads(line) for line in file if line.strip()]

        if not records:
            raise AssertionError("Log file contains no records.")

        required_fields = {
            "timestamp",
            "level",
            "logger",
            "environment",
            "message",
            "module",
            "function",
            "line",
            "process_id",
        }

        for record in records:
            if not required_fields.issubset(record):
                raise AssertionError("Missing required JSON log fields.")

        print(f"Log file: {log_file}")
        print(f"JSON records: {len(records)}")
        print(f"Maximum bytes: {file_handler.maxBytes}")
        print(f"Backup count: {file_handler.backupCount}")

        print("\n[SAMPLE JSON RECORD]\n")

        print(
            json.dumps(
                records[-1],
                indent=4,
            )
        )

    print("\n" + "=" * 60)
    print("LOGGING VALIDATION SUCCESSFUL")
    print("=" * 60)


if __name__ == "__main__":
    main()
