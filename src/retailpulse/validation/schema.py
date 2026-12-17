"""Schema validation utilities for retail datasets."""

from collections.abc import Sequence

from retailpulse.core.exceptions import SchemaValidationError


def validate_required_columns(
    available_columns: Sequence[str],
    required_columns: Sequence[str],
) -> None:
    """Verify that a dataset contains all required columns."""

    if isinstance(available_columns, str):
        raise TypeError("Available columns must be a sequence of column names.")

    if isinstance(required_columns, str):
        raise TypeError("Required columns must be a sequence of column names.")

    if not required_columns:
        raise ValueError("At least one required column must be specified.")

    if not all(
        isinstance(column, str) and column.strip() for column in required_columns
    ):
        raise ValueError("Required column names must be non-empty strings.")

    if not all(
        isinstance(column, str) and column.strip() for column in available_columns
    ):
        raise SchemaValidationError("The dataset contains invalid column names.")

    available = set(available_columns)
    required = set(required_columns)

    missing_columns = sorted(required - available)

    if missing_columns:
        missing = ", ".join(missing_columns)

        raise SchemaValidationError(f"Missing required columns: {missing}.")
