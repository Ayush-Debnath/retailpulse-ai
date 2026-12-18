"""Unit tests for dataset schema validation."""

import pytest

from retailpulse.core.exceptions import SchemaValidationError
from retailpulse.validation.schema import validate_required_columns


def test_valid_required_columns():
    """Accept a dataset containing all required columns."""

    validate_required_columns(
        ["product_id", "store_id", "quantity"],
        ["product_id", "store_id", "quantity"],
    )


def test_additional_optional_columns():
    """Allow additional columns from upstream departments."""

    validate_required_columns(
        ["product_id", "store_id", "quantity", "region"],
        ["product_id", "store_id"],
    )


def test_reordered_columns():
    """Validate column presence independently of ordering."""

    validate_required_columns(
        ["quantity", "store_id", "product_id"],
        ["product_id", "store_id", "quantity"],
    )


def test_available_columns_string_rejected():
    """Reject a single string supplied as available columns."""

    with pytest.raises(TypeError):
        validate_required_columns(
            "product_id",
            ["product_id"],
        )


def test_required_columns_string_rejected():
    """Reject a single string supplied as required columns."""

    with pytest.raises(TypeError):
        validate_required_columns(
            ["product_id"],
            "product_id",
        )


def test_empty_required_columns():
    """Require at least one mandatory column."""

    with pytest.raises(ValueError):
        validate_required_columns(
            ["product_id"],
            [],
        )


@pytest.mark.parametrize(
    "invalid_column",
    ["", "   ", None, 42],
)
def test_invalid_required_column_names(invalid_column):
    """Reject invalid column definitions in the schema contract."""

    with pytest.raises(ValueError):
        validate_required_columns(
            ["product_id"],
            ["product_id", invalid_column],
        )


@pytest.mark.parametrize(
    "invalid_column",
    ["", "   ", None, 42],
)
def test_invalid_available_column_names(invalid_column):
    """Reject invalid column names in the incoming dataset."""

    with pytest.raises(SchemaValidationError):
        validate_required_columns(
            ["product_id", invalid_column],
            ["product_id"],
        )


def test_multiple_missing_columns():
    """Report missing mandatory columns in deterministic order."""

    with pytest.raises(SchemaValidationError) as captured:
        validate_required_columns(
            ["quantity"],
            ["store_id", "product_id", "date"],
        )

    assert "date, product_id, store_id" in str(captured.value)
