"""Unit tests for CSV ingestion edge cases."""

import csv
from pathlib import Path
from unittest.mock import patch

import pytest

from retailpulse.core.exceptions import (
    DataIngestionError,
    SchemaValidationError,
)
from retailpulse.ingestion.files import read_csv_header


def test_utf8_bom_header(tmp_path):
    """Read a CSV exported with a UTF-8 byte order mark."""

    file = tmp_path / "sales.csv"

    file.write_text(
        "product_id,store_id,quantity\nP001,S001,10\n",
        encoding="utf-8-sig",
    )

    assert read_csv_header(file) == [
        "product_id",
        "store_id",
        "quantity",
    ]


def test_header_whitespace_removed(tmp_path):
    """Normalize surrounding whitespace in column names."""

    file = tmp_path / "sales.csv"

    file.write_text(
        " product_id , store_id , quantity \n",
        encoding="utf-8",
    )

    assert read_csv_header(file) == [
        "product_id",
        "store_id",
        "quantity",
    ]


def test_header_only_csv(tmp_path):
    """Accept a valid header independently of record availability."""

    file = tmp_path / "sales.csv"

    file.write_text(
        "product_id,store_id,quantity\n",
        encoding="utf-8",
    )

    assert read_csv_header(file) == [
        "product_id",
        "store_id",
        "quantity",
    ]


def test_quoted_header(tmp_path):
    """Preserve commas inside quoted column names."""

    file = tmp_path / "sales.csv"

    file.write_text(
        'product_id,"price, INR",quantity\n',
        encoding="utf-8",
    )

    assert read_csv_header(file) == [
        "product_id",
        "price, INR",
        "quantity",
    ]


@pytest.mark.parametrize(
    "header",
    [
        "\n",
        ",store_id,quantity\n",
        "product_id,,quantity\n",
        "product_id,store_id,\n",
        "product_id,   ,quantity\n",
    ],
)
def test_empty_column_names(tmp_path, header):
    """Reject empty and whitespace-only column names."""

    file = tmp_path / "sales.csv"

    file.write_text(header, encoding="utf-8")

    with pytest.raises(SchemaValidationError):
        read_csv_header(file)


def test_duplicate_columns_after_normalization(tmp_path):
    """Detect duplicate headers after whitespace removal."""

    file = tmp_path / "sales.csv"

    file.write_text(
        "product_id, quantity ,quantity\n",
        encoding="utf-8",
    )

    with pytest.raises(SchemaValidationError):
        read_csv_header(file)


def test_invalid_csv_encoding(tmp_path):
    """Reject unsupported CSV encodings."""

    file = tmp_path / "sales.csv"

    file.write_bytes(b"\xff\xfe\x80\x81")

    with pytest.raises(DataIngestionError) as captured:
        read_csv_header(file)

    assert isinstance(captured.value.__cause__, UnicodeDecodeError)


def test_malformed_csv_header(tmp_path):
    """Reject a CSV containing an unterminated quoted field."""

    file = tmp_path / "sales.csv"

    file.write_text(
        'product_id,"store_id,quantity',
        encoding="utf-8",
    )

    with pytest.raises(DataIngestionError) as captured:
        read_csv_header(file)

    assert isinstance(captured.value.__cause__, csv.Error)


@pytest.mark.parametrize(
    "error_type",
    [
        PermissionError,
        IsADirectoryError,
        OSError,
    ],
)
def test_csv_filesystem_errors(tmp_path, error_type):
    """Translate operating system failures into ingestion errors."""

    file = tmp_path / "sales.csv"

    native_error = error_type("Simulated CSV access failure.")

    with (
        patch.object(Path, "open", side_effect=native_error),
        pytest.raises(DataIngestionError) as captured,
    ):
        read_csv_header(file)

    assert captured.value.__cause__ is native_error
