"""Demonstrate retry behaviour and idempotent database writes."""

import sqlite3
from collections.abc import Callable
from contextlib import closing
from unittest.mock import Mock

from retailpulse.core.config import RetryConfig
from retailpulse.core.exceptions import (
    DatabaseConnectionError,
    SchemaValidationError,
)
from retailpulse.core.retry import (
    calculate_backoff,
    retry,
)

TEST_POLICY = RetryConfig(
    max_attempts=3,
    initial_delay_seconds=1.0,
    max_delay_seconds=30.0,
    backoff_multiplier=2.0,
    jitter_enabled=False,
)


def expect_failure(
    operation: Callable[[], object],
    expected_error: type[Exception],
) -> None:
    """Verify that an operation raises the expected error."""

    try:
        operation()

    except expected_error:
        return

    raise AssertionError("Expected exception was not raised.")


def check_backoff() -> None:
    """Verify deterministic exponential backoff."""

    delays = [calculate_backoff(attempt, TEST_POLICY) for attempt in range(1, 4)]

    print(f"Calculated delay ceilings: {delays}")

    if delays != [1.0, 2.0, 4.0]:
        raise AssertionError("Incorrect backoff calculation.")


def check_transient_failure() -> None:
    """Simulate a temporary database outage."""

    attempts = 0
    mock_sleep = Mock()

    @retry(
        safe_to_repeat=True,
        policy=TEST_POLICY,
        sleep_fn=mock_sleep,
    )
    def fetch_sales() -> str:
        nonlocal attempts

        attempts += 1

        if attempts < 3:
            raise DatabaseConnectionError("Simulated temporary database outage.")

        return "Sales data retrieved."

    result = fetch_sales()

    print(f"Result: {result}")
    print(f"Total attempts: {attempts}")
    print(f"Waiting operations: {mock_sleep.call_count}")

    if attempts != 3:
        raise AssertionError("Incorrect attempt count.")

    if mock_sleep.call_count != 2:
        raise AssertionError("Incorrect delay count.")


def check_permanent_failure() -> None:
    """Verify that schema failures are not retried."""

    attempts = 0
    mock_sleep = Mock()

    @retry(
        safe_to_repeat=True,
        policy=TEST_POLICY,
        sleep_fn=mock_sleep,
    )
    def validate_sales() -> None:
        nonlocal attempts

        attempts += 1

        raise SchemaValidationError("Required product identifier is missing.")

    expect_failure(
        validate_sales,
        SchemaValidationError,
    )

    print(f"Total attempts: {attempts}")

    if attempts != 1:
        raise AssertionError("Permanent failure was retried.")

    mock_sleep.assert_not_called()


def check_unsafe_operation() -> None:
    """Verify retry protection for unsafe operations."""

    attempts = 0

    @retry(
        safe_to_repeat=False,
        policy=TEST_POLICY,
    )
    def unsafe_insert() -> None:
        nonlocal attempts

        attempts += 1

        raise DatabaseConnectionError("Simulated connection interruption.")

    expect_failure(
        unsafe_insert,
        DatabaseConnectionError,
    )

    print(f"Total attempts: {attempts}")

    if attempts != 1:
        raise AssertionError("Unsafe operation was retried.")


def check_retry_exhaustion() -> None:
    """Verify that retry attempts remain bounded."""

    attempts = 0
    mock_sleep = Mock()

    @retry(
        safe_to_repeat=True,
        policy=TEST_POLICY,
        sleep_fn=mock_sleep,
    )
    def unavailable_service() -> None:
        nonlocal attempts

        attempts += 1

        raise DatabaseConnectionError("Simulated persistent outage.")

    expect_failure(
        unavailable_service,
        DatabaseConnectionError,
    )

    print(f"Total attempts: {attempts}")
    print(f"Waiting operations: {mock_sleep.call_count}")

    if attempts != TEST_POLICY.max_attempts:
        raise AssertionError("Retry limit was not respected.")

    if mock_sleep.call_count != 2:
        raise AssertionError("Unexpected number of delays.")


def check_idempotent_insert() -> None:
    """Simulate a committed write followed by lost acknowledgement."""

    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute(
            """
            CREATE TABLE sales (
                transaction_id TEXT PRIMARY KEY,
                revenue_paise INTEGER NOT NULL
            )
            """
        )

        attempts = 0
        mock_sleep = Mock()

        @retry(
            safe_to_repeat=True,
            policy=TEST_POLICY,
            sleep_fn=mock_sleep,
        )
        def insert_sale() -> None:
            nonlocal attempts

            attempts += 1

            connection.execute(
                """
                INSERT INTO sales (
                    transaction_id,
                    revenue_paise
                )
                VALUES (?, ?)
                ON CONFLICT(transaction_id)
                DO NOTHING
                """,
                ("TXN-1001", 50000),
            )

            connection.commit()

            if attempts == 1:
                raise DatabaseConnectionError(
                    "Simulated lost acknowledgement after commit."
                )

        insert_sale()

        row_count, revenue = connection.execute(
            """
            SELECT
                COUNT(*),
                SUM(revenue_paise)
            FROM sales
            """
        ).fetchone()

        print(f"Execution attempts: {attempts}")
        print(f"Stored transactions: {row_count}")
        print(f"Reported revenue: INR {revenue / 100:.2f}")

        if attempts != 2:
            raise AssertionError("Expected exactly two attempts.")

        if row_count != 1:
            raise AssertionError("Duplicate transaction detected.")

        if revenue != 50000:
            raise AssertionError("Incorrect revenue detected.")

        print("Duplicate transaction successfully prevented.")


def main() -> None:
    """Execute retry and recovery simulations."""

    print("=" * 65)
    print("RETAILPULSE AI - RETRY FRAMEWORK CHECK")
    print("=" * 65)

    print("\n[TEST 1: EXPONENTIAL BACKOFF]\n")
    check_backoff()

    print("\n[TEST 2: TRANSIENT FAILURE]\n")
    check_transient_failure()

    print("\n[TEST 3: PERMANENT FAILURE]\n")
    check_permanent_failure()

    print("\n[TEST 4: UNSAFE OPERATION]\n")
    check_unsafe_operation()

    print("\n[TEST 5: RETRY EXHAUSTION]\n")
    check_retry_exhaustion()

    print("\n[TEST 6: IDEMPOTENT DATABASE INSERT]\n")
    check_idempotent_insert()

    print("\n" + "=" * 65)
    print("RETRY FRAMEWORK VALIDATION SUCCESSFUL")
    print("=" * 65)


if __name__ == "__main__":
    main()
