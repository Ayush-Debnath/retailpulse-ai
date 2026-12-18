"""Inspect M5 source files without loading entire datasets into memory."""

import csv
from itertools import islice
from pathlib import Path

from retailpulse.core.paths import BRONZE_DIR
from retailpulse.ingestion.m5 import EXPECTED_FILES

RAW_DIR = BRONZE_DIR / "m5" / "raw"

SAMPLE_SIZE = 3
MAX_DISPLAY_COLUMNS = 25


def inspect_csv(file_path: Path) -> None:
    """Display source structure and a small sample of records."""

    print("\n" + "=" * 75)
    print(f"FILE: {file_path.name}")
    print("=" * 75)

    if not file_path.is_file():
        raise FileNotFoundError(f"Required source file is missing: {file_path.name}")

    size_mib = file_path.stat().st_size / (1024**2)

    with file_path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as source:
        reader = csv.reader(source)

        header = next(reader, None)

        if not header:
            raise ValueError(f"Missing CSV header: {file_path.name}")

        samples = list(islice(reader, SAMPLE_SIZE))

    duplicate_count = len(header) - len(set(header))

    print(f"File size      : {size_mib:.2f} MiB")
    print(f"Column count   : {len(header):,}")
    print(f"Duplicate names: {duplicate_count}")
    print(f"Sample rows    : {len(samples)}")

    print("\n[COLUMNS]")

    if len(header) <= MAX_DISPLAY_COLUMNS:
        indexes = list(range(len(header)))
    else:
        indexes = [
            *range(10),
            *range(len(header) - 5, len(header)),
        ]

        print("Showing first 10 and last 5 columns.")

    for index in indexes:
        print(f"{index + 1:>5}. {header[index]}")

    print("\n[SAMPLE RECORDS]")

    for row_number, row in enumerate(samples, start=1):
        print(f"\nRecord {row_number}")

        if len(row) != len(header):
            raise ValueError(
                f"Unexpected column count in sample row {row_number} "
                f"of {file_path.name}."
            )

        for index in indexes:
            value = row[index] or "<EMPTY>"

            print(f"  {header[index]:<25} {value}")

    day_columns = [
        column for column in header if column.startswith("d_") and column[2:].isdigit()
    ]

    if day_columns:
        print("\n[SALES HISTORY]")

        print(f"Daily columns: {len(day_columns):,}")
        print(f"First day    : {day_columns[0]}")
        print(f"Last day     : {day_columns[-1]}")


def main() -> None:
    """Inspect all expected M5 source datasets."""

    print("=" * 75)
    print("RETAILPULSE AI - SOURCE DATA INSPECTION")
    print("=" * 75)

    print(f"Source directory: {RAW_DIR}")

    for filename in EXPECTED_FILES:
        inspect_csv(RAW_DIR / filename)

    print("\n" + "=" * 75)
    print("SOURCE DATA INSPECTION COMPLETED")
    print("=" * 75)


if __name__ == "__main__":
    main()
