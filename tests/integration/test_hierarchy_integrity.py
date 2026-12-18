"""Integration tests for M5 product hierarchy integrity."""

from pathlib import Path

from retailpulse.core.paths import PROJECT_ROOT
from retailpulse.profiling.engine import (
    execute_sql_file,
    profiling_connection,
)

SQL_FILE = PROJECT_ROOT / "sql" / "quality" / "hierarchy_integrity.sql"


def test_valid_product_hierarchy(tmp_path: Path) -> None:
    """Accept a consistent product and store hierarchy."""

    source = tmp_path / "sales.csv"

    source.write_text(
        "id,item_id,dept_id,cat_id,store_id,state_id,d_1\n"
        "1,A,D,C,S,CA,1\n"
        "2,B,D,C,S,CA,0\n",
        encoding="utf-8",
    )

    with profiling_connection() as connection:
        result = execute_sql_file(
            connection,
            SQL_FILE,
            source,
        )[0]

    assert result["blank_rows"] == 0
    assert result["duplicate_ids"] == 0
    assert result["item_conflicts"] == 0
    assert result["department_conflicts"] == 0
    assert result["store_conflicts"] == 0


def test_invalid_product_hierarchy(tmp_path: Path) -> None:
    """Detect conflicting identifiers and hierarchy assignments."""

    source = tmp_path / "sales.csv"

    source.write_text(
        "id,item_id,dept_id,cat_id,store_id,state_id,d_1\n"
        "1,A,D,C,S,CA,1\n"
        "1,A,D,X,S,TX,0\n"
        "3,B, ,C,T,TX,1\n",
        encoding="utf-8",
    )

    with profiling_connection() as connection:
        result = execute_sql_file(
            connection,
            SQL_FILE,
            source,
        )[0]

    assert result["blank_rows"] == 1
    assert result["duplicate_ids"] == 1
    assert result["item_conflicts"] == 1
    assert result["department_conflicts"] == 1
    assert result["store_conflicts"] == 1
