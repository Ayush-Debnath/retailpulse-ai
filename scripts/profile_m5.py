"""Generate initial analytical profiles for M5 source datasets."""

import json
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from typing import Any

from retailpulse.core.exceptions import (
    DataValidationError,
    RetailPulseError,
)
from retailpulse.core.logger import get_logger
from retailpulse.core.paths import BRONZE_DIR, PROJECT_ROOT
from retailpulse.profiling.engine import (
    execute_multi_source_query,
    execute_sql_file,
    profiling_connection,
)
from retailpulse.validation.contracts import load_contract

logger = get_logger("profiling.m5")

RAW_DIR = BRONZE_DIR / "m5" / "raw"
SQL_DIR = PROJECT_ROOT / "sql" / "profiling"
OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "profiling"

PROFILES = {
    "sales": (
        "sales_overview.sql",
        "sales_train_evaluation.csv",
    ),
    "calendar": (
        "calendar_overview.sql",
        "calendar.csv",
    ),
    "prices": (
        "prices_overview.sql",
        "sell_prices.csv",
    ),
    "hierarchy": (
        "../quality/hierarchy_integrity.sql",
        "sales_train_evaluation.csv",
    ),
}


def serialize_value(value: Any) -> str | float:
    """Serialize DuckDB values for analytical JSON reports."""

    if isinstance(value, date):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def save_report(
    report: dict[str, Any],
    output_path: Path,
) -> None:
    """Persist the profiling report."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=4,
            default=serialize_value,
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )


def validate_join_inputs(
    profiles: dict[str, Any],
) -> None:
    """Prevent ambiguous lookup keys from inflating sales metrics."""

    sales = profiles["sales"]
    calendar = profiles["calendar"]
    prices = profiles["prices"]

    if sales["excess_product_store_rows"] > 0:
        raise DataValidationError("Duplicate product-store combinations detected.")

    if sales["missing_key_rows"] > 0:
        raise DataValidationError("Missing product-store identifiers detected.")

    if calendar["total_rows"] != calendar["unique_day_ids"]:
        raise DataValidationError("Calendar day identifiers are missing or duplicated.")

    if prices["excess_price_rows"] > 0:
        raise DataValidationError("Duplicate weekly selling price keys detected.")

    if prices["missing_key_rows"] > 0:
        raise DataValidationError("Missing weekly selling price identifiers detected.")


def main() -> int:
    """Execute M5 overview profiling queries."""

    print("=" * 75)
    print("RETAILPULSE AI - AUTOMATED DATA PROFILING")
    print("=" * 75)

    started = perf_counter()

    profiles: dict[str, Any] = {}

    try:
        with profiling_connection() as connection:
            for name, (sql_file, source_file) in PROFILES.items():
                print(f"\n[{name.upper()} PROFILE]\n")

                query_started = perf_counter()

                records = execute_sql_file(
                    connection,
                    SQL_DIR / sql_file,
                    RAW_DIR / source_file,
                )

                if len(records) != 1:
                    raise ValueError(f"Expected one aggregate row for {name}.")

                result = records[0]

                profiles[name] = result

                for metric, value in result.items():
                    print(f"{metric:<35} {value}")

                elapsed = perf_counter() - query_started

                print(f"\nQuery duration: {elapsed:.3f} seconds")

            validate_join_inputs(profiles)

            print("\n[DAILY SALES PROFILE]\n")

            query_started = perf_counter()

            daily_records = execute_multi_source_query(
                connection,
                SQL_DIR / "daily_sales.sql",
                [
                    RAW_DIR / "sales_train_evaluation.csv",
                    RAW_DIR / "calendar.csv",
                    RAW_DIR / "sell_prices.csv",
                ],
            )

            if len(daily_records) != 1:
                raise DataValidationError("Expected one daily sales profile.")

            daily = daily_records[0]

            contract = load_contract()

            dynamic = contract.tables["sales_evaluation"].dynamic_columns

            if dynamic is None:
                raise DataValidationError("Sales day contract is missing.")

            history_days = dynamic.end - dynamic.start + 1

            expected_rows = profiles["sales"]["total_rows"] * history_days

            if daily["observations"] != expected_rows:
                raise DataValidationError(
                    "Daily sales row reconciliation failed. "
                    f"Expected {expected_rows:,}, "
                    f"received {daily['observations']}."
                )

            profiles["daily_sales"] = daily

            for metric, value in daily.items():
                print(f"{metric:<35} {value}")

            elapsed = perf_counter() - query_started

            print(f"\nQuery duration: {elapsed:.3f} seconds")

        report = {
            "dataset": "m5-forecasting-accuracy",
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "profiles": profiles,
        }

        report_path = OUTPUT_DIR / "m5_overview.json"

        save_report(report, report_path)

    except (RetailPulseError, OSError, ValueError):
        logger.exception("M5 data profiling failed.")
        return 1

    print("\n" + "=" * 75)
    print("DATA PROFILING COMPLETED")
    print("=" * 75)

    print(f"Report: {report_path}")
    print(f"Duration: {perf_counter() - started:.3f} seconds")

    return 0


if __name__ == "__main__":
    sys.exit(main())
