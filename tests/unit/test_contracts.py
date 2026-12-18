"""Unit tests for dataset schema contracts."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from retailpulse.core.exceptions import (
    ConfigurationError,
    SchemaValidationError,
)
from retailpulse.ingestion.m5 import EXPECTED_FILES
from retailpulse.validation.contracts import (
    DynamicColumnContract,
    TableContract,
    load_contract,
    validate_contract_header,
)


@pytest.fixture
def table() -> TableContract:
    """Build a small synthetic sales contract."""

    return TableContract.model_validate(
        {
            "filename": "sales.csv",
            "grain": "product_store",
            "primary_key": ["item_id"],
            "expected_columns": 4,
            "columns": {
                "item_id": {
                    "type": "string",
                    "nullable": False,
                }
            },
            "dynamic_columns": {
                "prefix": "d_",
                "start": 1,
                "end": 3,
                "type": "integer",
                "nullable": False,
                "minimum": 0,
            },
        }
    )


def test_load_m5_contract() -> None:
    """Verify that the committed M5 contract is valid."""

    contract = load_contract()

    assert contract.dataset == "m5-forecasting-accuracy"
    assert contract.version == "1.0"
    assert len(contract.tables) == 5

    assert {table.filename for table in contract.tables.values()} == set(EXPECTED_FILES)


@pytest.mark.parametrize(
    ("table_name", "expected_count"),
    [
        ("calendar", 14),
        ("sales_evaluation", 1947),
        ("sales_validation", 1919),
        ("sell_prices", 4),
        ("submission", 29),
    ],
)
def test_m5_column_counts(
    table_name: str,
    expected_count: int,
) -> None:
    """Verify expanded M5 column counts."""

    contract = load_contract()

    assert len(contract.tables[table_name].column_names()) == expected_count


def test_dynamic_column_expansion(table: TableContract) -> None:
    """Verify numbered column generation."""

    assert table.column_names() == [
        "item_id",
        "d_1",
        "d_2",
        "d_3",
    ]


def test_valid_header(table: TableContract) -> None:
    """Accept an exact schema match."""

    validate_contract_header(
        ["item_id", "d_1", "d_2", "d_3"],
        table,
    )


@pytest.mark.parametrize(
    ("header", "message"),
    [
        (
            ["item_id", "d_1", "d_3"],
            "Missing columns",
        ),
        (
            ["item_id", "d_1", "d_2", "d_3", "extra"],
            "Unexpected columns",
        ),
        (
            ["item_id", "d_1", "d_1", "d_3"],
            "Duplicate source columns",
        ),
        (
            ["item_id", "d_2", "d_1", "d_3"],
            "Incorrect column order",
        ),
        (
            ["ITEM_ID", "d_1", "d_2", "d_3"],
            "Missing columns",
        ),
        (
            [],
            "Missing columns",
        ),
    ],
)
def test_invalid_headers(
    table: TableContract,
    header: list[str],
    message: str,
) -> None:
    """Reject structural schema violations."""

    with pytest.raises(SchemaValidationError, match=message):
        validate_contract_header(header, table)


def test_invalid_dynamic_range() -> None:
    """Reject a reversed column range."""

    with pytest.raises(ValidationError):
        DynamicColumnContract(
            prefix="d_",
            start=10,
            end=5,
            type="integer",
            nullable=False,
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("expected_columns", 10),
        ("primary_key", ["unknown_column"]),
        ("primary_key", ["item_id", "item_id"]),
        ("filename", "../sales.csv"),
        ("filename", "sales.txt"),
    ],
)
def test_invalid_table_configuration(
    table: TableContract,
    field: str,
    value: object,
) -> None:
    """Reject internally inconsistent table definitions."""

    config = table.model_dump()
    config[field] = value

    with pytest.raises(ValidationError):
        TableContract.model_validate(config)


def test_nullable_primary_key(table: TableContract) -> None:
    """Reject nullable primary key columns."""

    config = table.model_dump()

    config["columns"]["item_id"]["nullable"] = True

    with pytest.raises(ValidationError, match="cannot be nullable"):
        TableContract.model_validate(config)


def test_missing_contract_file(tmp_path: Path) -> None:
    """Translate missing contract files into configuration errors."""

    with pytest.raises(ConfigurationError) as captured:
        load_contract(tmp_path / "missing.yaml")

    assert isinstance(captured.value.__cause__, FileNotFoundError)


def test_invalid_yaml(tmp_path: Path) -> None:
    """Reject malformed YAML documents."""

    path = tmp_path / "broken.yaml"

    path.write_text("tables: [invalid", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        load_contract(path)


def test_empty_contract(tmp_path: Path) -> None:
    """Reject an empty contract document."""

    path = tmp_path / "empty.yaml"

    path.write_text("", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        load_contract(path)


def test_price_primary_key() -> None:
    """Protect the expected weekly selling price grain."""

    contract = load_contract()

    assert contract.tables["sell_prices"].primary_key == [
        "store_id",
        "item_id",
        "wm_yr_wk",
    ]
