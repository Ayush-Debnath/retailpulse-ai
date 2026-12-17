"""Integration tests for ERP CSV ingestion and schema validation."""

from pathlib import Path

import pytest

from retailpulse.core.exceptions import SchemaValidationError
from retailpulse.ingestion.files import read_csv_header
from retailpulse.validation.schema import validate_required_columns

MANDATORY_COLUMNS = [
    "product_id",
    "store_id",
    "quantity",
    "sales_date",
]


def test_valid_erp_sales_export(tmp_path: Path) -> None:
    """Verify valid ERP CSV export with BOM, whitespace, and optional column."""
    csv_file = tmp_path / "erp_sales_valid.csv"
    csv_content = (
        " product_id , store_id , quantity , sales_date , region \n"
        "P001,S001,10,2026-12-01,North\n"
        "P002,S002,15,2026-12-01,South\n"
    )
    csv_file.write_text(csv_content, encoding="utf-8-sig")

    extracted_header = read_csv_header(csv_file)

    assert extracted_header == [
        "product_id",
        "store_id",
        "quantity",
        "sales_date",
        "region",
    ]
    assert "region" in extracted_header

    validate_required_columns(
        available_columns=extracted_header,
        required_columns=MANDATORY_COLUMNS,
    )


def test_invalid_erp_sales_export(tmp_path: Path) -> None:
    """Verify ERP CSV export missing sales_date fails schema validation."""
    csv_file = tmp_path / "erp_sales_invalid.csv"
    csv_content = (
        " product_id , store_id , quantity , region \n"
        "P001,S001,10,North\n"
        "P002,S002,15,South\n"
    )
    csv_file.write_text(csv_content, encoding="utf-8-sig")

    extracted_header = read_csv_header(csv_file)

    assert extracted_header == [
        "product_id",
        "store_id",
        "quantity",
        "region",
    ]

    with pytest.raises(SchemaValidationError) as captured:
        validate_required_columns(
            available_columns=extracted_header,
            required_columns=MANDATORY_COLUMNS,
        )

    error = captured.value
    assert error.error_code == "RP-VAL-001"
    assert "sales_date" in str(error)
    assert error.retryable is False
