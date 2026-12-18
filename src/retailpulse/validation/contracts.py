"""Machine-readable schema contracts for retail source datasets."""

from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from retailpulse.core.exceptions import ConfigurationError, SchemaValidationError
from retailpulse.core.paths import PROJECT_ROOT

CONTRACT_FILE = PROJECT_ROOT / "configs" / "contracts" / "m5.yaml"


class ColumnContract(BaseModel):
    """Define expected properties of a source column."""

    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["string", "integer", "decimal", "numeric", "date"]
    nullable: bool
    minimum: float | None = None
    maximum: float | None = None
    exclusive_minimum: float | None = None
    allowed_values: list[int | str] | None = None


class DynamicColumnContract(ColumnContract):
    """Define a numbered sequence of columns."""

    prefix: str = Field(min_length=1)
    start: int = Field(ge=1)
    end: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        """Reject inverted dynamic column ranges."""

        if self.end < self.start:
            raise ValueError("Dynamic column end must be at least start.")

        return self


class TableContract(BaseModel):
    """Define the structural contract for a source table."""

    model_config = ConfigDict(extra="forbid", strict=True)

    filename: str = Field(min_length=1)
    grain: str = Field(min_length=1)
    primary_key: list[str] = Field(min_length=1)
    expected_columns: int = Field(gt=0)
    columns: dict[str, ColumnContract] = Field(min_length=1)
    dynamic_columns: DynamicColumnContract | None = None

    def column_names(self) -> list[str]:
        """Expand static and dynamic column names."""

        names = list(self.columns)

        if self.dynamic_columns is not None:
            dynamic = self.dynamic_columns

            names.extend(
                f"{dynamic.prefix}{number}"
                for number in range(dynamic.start, dynamic.end + 1)
            )

        return names

    @model_validator(mode="after")
    def validate_structure(self) -> Self:
        """Ensure the contract is internally consistent."""

        names = self.column_names()

        if len(names) != self.expected_columns:
            raise ValueError(
                f"Expected {self.expected_columns} columns, "
                f"but contract defines {len(names)}."
            )

        if len(names) != len(set(names)):
            raise ValueError("Contract contains duplicate column names.")

        if len(self.primary_key) != len(set(self.primary_key)):
            raise ValueError("Primary key contains duplicate columns.")

        missing_keys = set(self.primary_key) - set(self.columns)

        if missing_keys:
            raise ValueError(f"Undefined primary key columns: {sorted(missing_keys)}")

        if any(self.columns[key].nullable for key in self.primary_key):
            raise ValueError("Primary key columns cannot be nullable.")

        if "/" in self.filename or "\\" in self.filename:
            raise ValueError("Dataset filename must not contain directories.")

        if not self.filename.endswith(".csv"):
            raise ValueError("Dataset filename must end with .csv.")

        return self


class DatasetContract(BaseModel):
    """Define all source tables belonging to a dataset."""

    model_config = ConfigDict(extra="forbid", strict=True)

    version: str = Field(min_length=1)
    dataset: str = Field(min_length=1)
    tables: dict[str, TableContract] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_filenames(self) -> Self:
        """Ensure each table refers to a distinct source file."""

        filenames = [table.filename for table in self.tables.values()]

        if len(filenames) != len(set(filenames)):
            raise ValueError("Duplicate source filenames in contract.")

        return self


def load_contract(path: Path = CONTRACT_FILE) -> DatasetContract:
    """Load and validate a YAML dataset contract."""

    try:
        content = path.read_text(encoding="utf-8")
        raw_contract = yaml.safe_load(content)

        return DatasetContract.model_validate(raw_contract)

    except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as error:
        raise ConfigurationError(
            f"Unable to load dataset contract: {path.name}"
        ) from error


def validate_contract_header(
    header: list[str],
    contract: TableContract,
) -> None:
    """Validate the exact source header against its declared contract."""

    expected = contract.column_names()

    if len(header) != len(set(header)):
        raise SchemaValidationError(f"Duplicate source columns in {contract.filename}.")

    if header == expected:
        return

    missing = sorted(set(expected) - set(header))
    unexpected = sorted(set(header) - set(expected))

    if missing or unexpected:
        raise SchemaValidationError(
            f"Schema mismatch in {contract.filename}. "
            f"Missing columns: {missing[:10]}. "
            f"Unexpected columns: {unexpected[:10]}."
        )

    raise SchemaValidationError(f"Incorrect column order in {contract.filename}.")
