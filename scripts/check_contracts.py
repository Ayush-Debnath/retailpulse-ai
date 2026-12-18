"""Validate M5 Bronze source headers against declared contracts."""

import sys

from retailpulse.core.exceptions import RetailPulseError, SchemaValidationError
from retailpulse.core.logger import get_logger
from retailpulse.core.paths import BRONZE_DIR
from retailpulse.ingestion.files import read_csv_header
from retailpulse.ingestion.m5 import EXPECTED_FILES
from retailpulse.validation.contracts import (
    load_contract,
    validate_contract_header,
)

logger = get_logger("validation.contracts")

RAW_DIR = BRONZE_DIR / "m5" / "raw"


def main() -> int:
    """Execute source contract verification."""

    print("=" * 75)
    print("RETAILPULSE AI - DATA CONTRACT VALIDATION")
    print("=" * 75)

    try:
        contract = load_contract()

        print(f"\nDataset: {contract.dataset}")
        print(f"Contract version: {contract.version}")
        print(f"Tables: {len(contract.tables)}")

        contracted_files = {table.filename for table in contract.tables.values()}

        if contracted_files != set(EXPECTED_FILES):
            raise SchemaValidationError(
                "Contract file inventory differs from acquisition inventory."
            )

        print()

        for table in contract.tables.values():
            file_path = RAW_DIR / table.filename

            header = read_csv_header(file_path)

            validate_contract_header(header, table)

            print(f"[PASS] {table.filename}")
            print(f"       Columns: {len(header):,}")
            print(f"       Grain: {table.grain}")
            print(f"       Expected key: {', '.join(table.primary_key)}")
            print()

    except RetailPulseError:
        logger.exception("Dataset contract validation failed.")
        return 1

    print("=" * 75)
    print("ALL SOURCE HEADERS MATCH THEIR CONTRACTS")
    print("=" * 75)

    return 0


if __name__ == "__main__":
    sys.exit(main())
