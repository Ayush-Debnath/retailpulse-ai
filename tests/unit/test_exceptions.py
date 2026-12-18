"""Automated tests for application exception behaviour."""

import pytest
import yaml
from pydantic import ValidationError

from retailpulse.core.config import load_yaml_config
from retailpulse.core.exceptions import (
    ConfigurationError,
    DatabaseConnectionError,
    DataError,
    DataSourceNotFoundError,
    InvalidLeadTimeError,
    RetailPulseError,
    SchemaValidationError,
)
from retailpulse.core.tracking import get_error_metadata
from retailpulse.ingestion.files import read_csv_header
from retailpulse.validation.inventory import validate_lead_time
from retailpulse.validation.schema import validate_required_columns


def test_missing_file_preserves_cause(tmp_path):
    """Verify that missing file errors retain their original cause."""

    file_path = tmp_path / "missing.csv"

    with pytest.raises(DataSourceNotFoundError) as exc_info:
        read_csv_header(file_path)

    assert isinstance(
        exc_info.value.__cause__,
        FileNotFoundError,
    )

    assert exc_info.value.error_code == "RP-ING-001"
    assert exc_info.value.retryable is False


def test_missing_columns():
    """Verify detection of missing required columns."""

    with pytest.raises(
        SchemaValidationError,
        match="product_id",
    ):
        validate_required_columns(
            available_columns=["store_id", "sales"],
            required_columns=["store_id", "product_id", "sales"],
        )


def test_valid_csv_header(tmp_path):
    """Verify successful CSV header extraction."""

    file_path = tmp_path / "sales.csv"

    file_path.write_text(
        "store_id,product_id,sales\nS1,P1,10\n",
        encoding="utf-8",
    )

    result = read_csv_header(file_path)

    assert result == ["store_id", "product_id", "sales"]


def test_empty_csv(tmp_path):
    """Verify rejection of empty input files."""

    file_path = tmp_path / "empty.csv"
    file_path.touch()

    with pytest.raises(SchemaValidationError) as exc_info:
        read_csv_header(file_path)

    assert isinstance(exc_info.value.__cause__, StopIteration)


def test_duplicate_csv_columns(tmp_path):
    """Verify rejection of duplicate CSV headers."""

    file_path = tmp_path / "duplicate.csv"

    file_path.write_text(
        "store_id,sales,sales\nS1,10,20\n",
        encoding="utf-8",
    )

    with pytest.raises(
        SchemaValidationError,
        match="duplicate",
    ):
        read_csv_header(file_path)


def test_malformed_yaml(tmp_path):
    """Verify that YAML parser failures are preserved."""

    file_path = tmp_path / "invalid.yaml"

    file_path.write_text(
        "project: [invalid",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError) as exc_info:
        load_yaml_config(file_path)

    assert isinstance(exc_info.value.__cause__, yaml.YAMLError)


def test_invalid_configuration(tmp_path):
    """Verify translated Pydantic validation errors."""

    file_path = tmp_path / "incomplete.yaml"

    file_path.write_text(
        "project:\n  name: RetailPulse\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError) as exc_info:
        load_yaml_config(file_path)

    assert isinstance(exc_info.value.__cause__, ValidationError)


@pytest.mark.parametrize(
    "lead_time",
    [0, 1, 7, 30],
)
def test_valid_lead_time(lead_time):
    """Verify valid supplier lead times."""

    assert validate_lead_time(lead_time) is None


@pytest.mark.parametrize(
    "lead_time",
    [-7, -1, 3.5, "7", None, True, False],
)
def test_invalid_lead_time(lead_time):
    """Verify rejection of invalid supplier lead times."""

    with pytest.raises(InvalidLeadTimeError):
        validate_lead_time(lead_time)


def test_exception_inheritance():
    """Verify domain exception hierarchy."""

    error = SchemaValidationError()

    assert isinstance(error, DataError)
    assert isinstance(error, RetailPulseError)


def test_retryable_metadata():
    """Verify retry metadata for transient failures."""

    error = DatabaseConnectionError()

    metadata = get_error_metadata(error)

    assert metadata["error_code"] == "RP-DB-001"
    assert metadata["retryable"] is True


def test_unexpected_error_metadata():
    """Verify fallback classification."""

    metadata = get_error_metadata(RuntimeError("Unexpected failure."))

    assert metadata["error_code"] == "RP-UNEXPECTED-001"
    assert metadata["retryable"] is False


def test_public_error_protection():
    """Verify that internal error context is excluded."""

    error = SchemaValidationError("Internal supplier reference ABC-123.")

    public_error = error.to_public_dict()

    assert public_error["error_code"] == "RP-VAL-001"
    assert public_error["message"] == error.default_message
    assert "ABC-123" not in str(public_error)
    assert "retryable" not in public_error
    assert "error_type" not in public_error
