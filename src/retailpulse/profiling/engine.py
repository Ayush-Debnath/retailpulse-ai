"""Reusable DuckDB engine for retail data profiling."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import duckdb

from retailpulse.core.exceptions import (
    DatabaseQueryError,
    DataSourceNotFoundError,
)
from retailpulse.core.logger import get_logger

logger = get_logger("profiling.engine")


@contextmanager
def profiling_connection() -> Iterator[duckdb.DuckDBPyConnection]:
    """Create an isolated DuckDB analytical connection."""

    connection = duckdb.connect(database=":memory:")

    try:
        connection.execute("SET threads = 4")
        connection.execute("SET memory_limit = '4GB'")

        logger.info("DuckDB profiling connection initialized.")

        yield connection

    finally:
        connection.close()

        logger.info("DuckDB profiling connection closed.")


def execute_query(
    connection: duckdb.DuckDBPyConnection,
    query: str,
    parameters: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """Execute an analytical query and return named records."""

    try:
        result = connection.execute(query, parameters or [])

        columns = [description[0] for description in result.description]

        rows = result.fetchall()

        return [dict(zip(columns, row, strict=True)) for row in rows]

    except duckdb.Error as error:
        raise DatabaseQueryError("DuckDB profiling query failed.") from error


def execute_sql_file(
    connection: duckdb.DuckDBPyConnection,
    sql_path: Path,
    source_path: Path,
) -> list[dict[str, Any]]:
    """Execute a parameterized SQL file against a CSV source."""

    if not sql_path.is_file():
        raise DataSourceNotFoundError(f"SQL file does not exist: {sql_path.name}")

    if not source_path.is_file():
        raise DataSourceNotFoundError(f"Source file does not exist: {source_path.name}")

    query = sql_path.read_text(encoding="utf-8")

    if not query.strip():
        raise DatabaseQueryError(f"SQL file is empty: {sql_path.name}")

    return execute_query(
        connection,
        query,
        [str(source_path.resolve())],
    )


def execute_multi_source_query(
    connection: duckdb.DuckDBPyConnection,
    sql_path: Path,
    source_paths: list[Path],
) -> list[dict[str, Any]]:
    """Execute a profiling query referencing multiple CSV sources."""

    if not sql_path.is_file():
        raise DataSourceNotFoundError(f"SQL file does not exist: {sql_path.name}")

    if not source_paths:
        raise ValueError("At least one source file is required.")

    for source_path in source_paths:
        if not source_path.is_file():
            raise DataSourceNotFoundError(
                f"Source file does not exist: {source_path.name}"
            )

    query = sql_path.read_text(encoding="utf-8")

    if not query.strip():
        raise DatabaseQueryError(f"SQL file is empty: {sql_path.name}")

    parameters = [str(source_path.resolve()) for source_path in source_paths]

    return execute_query(
        connection,
        query,
        parameters,
    )
