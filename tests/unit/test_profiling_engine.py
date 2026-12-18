"""Automated tests for the DuckDB profiling engine."""

from pathlib import Path

import duckdb
import pytest
from scripts.profile_m5 import validate_join_inputs

from retailpulse.core.exceptions import (
    DatabaseQueryError,
    DataSourceNotFoundError,
    DataValidationError,
)
from retailpulse.core.paths import PROJECT_ROOT
from retailpulse.profiling.engine import (
    execute_multi_source_query,
    execute_query,
    execute_sql_file,
    profiling_connection,
)


def test_connection_executes_query() -> None:
    """Verify that DuckDB executes analytical queries."""

    with profiling_connection() as connection:
        result = execute_query(
            connection,
            "SELECT 10 * 20 AS result",
        )

    assert result == [{"result": 200}]


def test_connection_closes() -> None:
    """Verify connection cleanup after normal execution."""

    with profiling_connection() as connection:
        connection.execute("SELECT 1")

    with pytest.raises(duckdb.ConnectionException):
        connection.execute("SELECT 1")


def test_parameterized_query() -> None:
    """Verify bound SQL parameters."""

    with profiling_connection() as connection:
        result = execute_query(
            connection,
            "SELECT ? + ? AS total",
            [10, 20],
        )

    assert result == [{"total": 30}]


def test_invalid_sql() -> None:
    """Translate DuckDB failures into domain exceptions."""

    with (
        profiling_connection() as connection,
        pytest.raises(DatabaseQueryError) as captured,
    ):
        execute_query(
            connection,
            "SELECT * FROM missing_table",
        )

    assert isinstance(captured.value.__cause__, duckdb.Error)


def test_execute_sql_file(tmp_path: Path) -> None:
    """Verify SQL execution against a real temporary CSV."""

    source = tmp_path / "sales.csv"
    sql = tmp_path / "sales.sql"

    source.write_text(
        "item_id,units\nA,10\nB,20\n",
        encoding="utf-8",
    )

    sql.write_text(
        "SELECT SUM(units) AS total FROM read_csv_auto(?)",
        encoding="utf-8",
    )

    with profiling_connection() as connection:
        result = execute_sql_file(
            connection,
            sql,
            source,
        )

    assert result == [{"total": 30}]


def test_missing_sql_file(tmp_path: Path) -> None:
    """Reject missing SQL files."""

    with (
        profiling_connection() as connection,
        pytest.raises(DataSourceNotFoundError),
    ):
        execute_sql_file(
            connection,
            tmp_path / "missing.sql",
            tmp_path / "sales.csv",
        )


def test_missing_csv_file(tmp_path: Path) -> None:
    """Reject missing CSV sources."""

    sql = tmp_path / "query.sql"

    sql.write_text("SELECT 1", encoding="utf-8")

    with (
        profiling_connection() as connection,
        pytest.raises(DataSourceNotFoundError),
    ):
        execute_sql_file(
            connection,
            sql,
            tmp_path / "missing.csv",
        )


def test_empty_sql_file(tmp_path: Path) -> None:
    """Reject empty SQL queries."""

    sql = tmp_path / "empty.sql"
    source = tmp_path / "sales.csv"

    sql.write_text("", encoding="utf-8")
    source.write_text("id\n1\n", encoding="utf-8")

    with (
        profiling_connection() as connection,
        pytest.raises(DatabaseQueryError),
    ):
        execute_sql_file(connection, sql, source)


def test_empty_source_list(tmp_path: Path) -> None:
    """Reject multi-source queries without source files."""

    sql = tmp_path / "query.sql"

    sql.write_text("SELECT 1", encoding="utf-8")

    with (
        profiling_connection() as connection,
        pytest.raises(ValueError),
    ):
        execute_multi_source_query(connection, sql, [])


def test_duplicate_price_keys_rejected() -> None:
    """Prevent price-key duplication from inflating revenue."""

    profiles = {
        "sales": {
            "excess_product_store_rows": 0,
            "missing_key_rows": 0,
        },
        "calendar": {
            "total_rows": 10,
            "unique_day_ids": 10,
        },
        "prices": {
            "excess_price_rows": 1,
            "missing_key_rows": 0,
        },
    }

    with pytest.raises(
        DataValidationError,
        match="Duplicate weekly",
    ):
        validate_join_inputs(profiles)


def test_daily_sales_profile(tmp_path: Path) -> None:
    """Verify unpivoting, missing prices and revenue calculations."""

    sales = tmp_path / "sales.csv"
    calendar = tmp_path / "calendar.csv"
    prices = tmp_path / "prices.csv"

    sales.write_text(
        "store_id,item_id,d_1,d_2,d_3,d_4\nS,A,2,0,,5\n",
        encoding="utf-8",
    )

    calendar.write_text(
        "d,wm_yr_wk\nd_1,1\nd_2,1\nd_3,1\nd_4,2\n",
        encoding="utf-8",
    )

    prices.write_text(
        "store_id,item_id,wm_yr_wk,sell_price\nS,A,1,3\n",
        encoding="utf-8",
    )

    sql = PROJECT_ROOT / "sql" / "profiling" / "daily_sales.sql"

    with profiling_connection() as connection:
        result = execute_multi_source_query(
            connection,
            sql,
            [sales, calendar, prices],
        )[0]

    assert result["observations"] == 4
    assert result["invalid_cells"] == 1
    assert result["zero_days"] == 1
    assert result["zero_pct"] == pytest.approx(33.33)
    assert result["missing_price_days"] == 1
    assert result["unpriced_positive_days"] == 1
    assert result["total_units"] == 7
    assert result["priced_units"] == 2
    assert result["estimated_priced_revenue"] == 6
    assert result["estimated_asp"] == pytest.approx(3.0)
