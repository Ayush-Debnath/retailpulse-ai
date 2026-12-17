"""Validate exception translation and pipeline failure tracking."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from pydantic import ValidationError

from retailpulse.core.config import load_yaml_config
from retailpulse.core.exceptions import (
    ConfigurationError,
    DataSourceNotFoundError,
    InvalidLeadTimeError,
    SchemaValidationError,
)
from retailpulse.core.tracking import (
    PipelineTracker,
    get_error_metadata,
    track_pipeline,
)
from retailpulse.ingestion.files import read_csv_header
from retailpulse.validation.inventory import validate_lead_time
from retailpulse.validation.schema import validate_required_columns


@track_pipeline("source_inspection")
def inspect_sales_source(
    tracker: PipelineTracker,
    file_path: Path,
) -> list[str]:
    """Inspect a retail CSV source and validate its schema."""

    with tracker.stage("read_csv_header"):
        columns = read_csv_header(file_path)

    with tracker.stage("validate_schema"):
        validate_required_columns(
            available_columns=columns,
            required_columns=[
                "store_id",
                "product_id",
                "sales",
            ],
        )

    return columns


def check_missing_file(directory: Path) -> None:
    """Verify file-related exception chaining."""

    missing_file = directory / "missing_sales.csv"

    try:
        inspect_sales_source(missing_file)

    except DataSourceNotFoundError as error:
        if not isinstance(
            error.__cause__,
            FileNotFoundError,
        ):
            raise TypeError("Original file exception was lost.") from error

        print(json.dumps(error.to_dict(), indent=4))

        print(
            "Original cause:",
            type(error.__cause__).__name__,
        )

    else:
        raise AssertionError("Missing file was accepted.")


def check_invalid_schema(directory: Path) -> None:
    """Verify missing required column detection."""

    file_path = directory / "invalid_schema.csv"

    file_path.write_text(
        "store_id,sales\nS001,100\n",
        encoding="utf-8",
    )

    try:
        inspect_sales_source(file_path)

    except SchemaValidationError as error:
        if "product_id" not in error.message:
            raise AssertionError("Missing column was not identified.") from error

        print(json.dumps(error.to_dict(), indent=4))

    else:
        raise AssertionError("Invalid schema was accepted.")


def check_valid_schema(directory: Path) -> None:
    """Verify successful CSV header inspection."""

    file_path = directory / "valid_sales.csv"

    file_path.write_text(
        "store_id,product_id,sales\nS001,P001,100\n",
        encoding="utf-8",
    )

    columns = inspect_sales_source(file_path)

    if columns != ["store_id", "product_id", "sales"]:
        raise AssertionError("Unexpected CSV header.")

    print("Valid CSV schema accepted.")


def check_malformed_yaml(directory: Path) -> None:
    """Verify malformed YAML exception translation."""

    file_path = directory / "invalid.yaml"

    file_path.write_text(
        "project: [invalid",
        encoding="utf-8",
    )

    try:
        load_yaml_config(file_path)

    except ConfigurationError as error:
        if not isinstance(error.__cause__, yaml.YAMLError):
            raise TypeError("YAML parser exception was not preserved.") from error

        print("Malformed YAML correctly rejected.")

    else:
        raise AssertionError("Malformed YAML was accepted.")


def check_invalid_configuration(directory: Path) -> None:
    """Verify Pydantic validation exception translation."""

    file_path = directory / "incomplete.yaml"

    file_path.write_text(
        "project:\n  name: RetailPulse\n",
        encoding="utf-8",
    )

    try:
        load_yaml_config(file_path)

    except ConfigurationError as error:
        if not isinstance(error.__cause__, ValidationError):
            raise TypeError("Pydantic validation cause was lost.") from error

        print("Invalid configuration correctly rejected.")

    else:
        raise AssertionError("Invalid configuration was accepted.")


def check_inventory_validation() -> None:
    """Verify inventory business rule validation."""

    validate_lead_time(7)
    validate_lead_time(0)

    try:
        validate_lead_time(-7)

    except InvalidLeadTimeError as error:
        print(json.dumps(error.to_dict(), indent=4))

    else:
        raise AssertionError("Negative lead time was accepted.")


def check_unexpected_error() -> None:
    """Verify fallback classification for unexpected exceptions."""

    error = RuntimeError("Simulated unexpected failure.")

    metadata = get_error_metadata(error)

    if metadata["error_code"] != "RP-UNEXPECTED-001":
        raise AssertionError("Unexpected error classification failed.")

    if metadata["retryable"]:
        raise AssertionError("Unexpected failures must not be automatically retried.")

    print("Unexpected error classification verified.")


def main() -> None:
    """Execute all exception integration checks."""

    print("=" * 65)
    print("RETAILPULSE AI - ERROR HANDLING CHECK")
    print("=" * 65)

    with TemporaryDirectory() as temporary_directory:
        directory = Path(temporary_directory)

        print("\n[TEST 1: MISSING CSV FILE]\n")
        check_missing_file(directory)

        print("\n[TEST 2: INVALID CSV SCHEMA]\n")
        check_invalid_schema(directory)

        print("\n[TEST 3: VALID CSV SCHEMA]\n")
        check_valid_schema(directory)

        print("\n[TEST 4: MALFORMED YAML]\n")
        check_malformed_yaml(directory)

        print("\n[TEST 5: INVALID CONFIGURATION]\n")
        check_invalid_configuration(directory)

        print("\n[TEST 6: INVALID INVENTORY LEAD TIME]\n")
        check_inventory_validation()

        print("\n[TEST 7: UNEXPECTED ERROR]\n")
        check_unexpected_error()

    print("\n" + "=" * 65)
    print("ERROR HANDLING VALIDATION SUCCESSFUL")
    print("=" * 65)


if __name__ == "__main__":
    main()
