"""Automated tests for retry and recovery behaviour."""

from unittest.mock import MagicMock, Mock, call

import pytest
from pydantic import ValidationError

from retailpulse.core.config import RetryConfig
from retailpulse.core.exceptions import (
    DatabaseConnectionError,
    InvalidLeadTimeError,
    SchemaValidationError,
)
from retailpulse.core.retry import (
    calculate_backoff,
    retry,
)


@pytest.fixture
def policy():
    """Provide a deterministic retry policy."""

    return RetryConfig(
        max_attempts=3,
        initial_delay_seconds=1.0,
        max_delay_seconds=30.0,
        backoff_multiplier=2.0,
        jitter_enabled=False,
    )


@pytest.mark.parametrize(
    ("attempt", "expected"),
    [
        (1, 1.0),
        (2, 2.0),
        (3, 4.0),
    ],
)
def test_exponential_backoff(
    policy,
    attempt,
    expected,
):
    """Verify exponential delay calculation."""

    assert (
        calculate_backoff(
            attempt,
            policy,
        )
        == expected
    )


def test_backoff_cap():
    """Verify maximum delay enforcement."""

    policy = RetryConfig(
        max_attempts=6,
        initial_delay_seconds=1.0,
        max_delay_seconds=5.0,
        backoff_multiplier=2.0,
        jitter_enabled=False,
    )

    assert calculate_backoff(5, policy) == 5.0


def test_jitter():
    """Verify full jitter boundaries."""

    policy = RetryConfig(
        max_attempts=3,
        initial_delay_seconds=1.0,
        max_delay_seconds=30.0,
        backoff_multiplier=2.0,
        jitter_enabled=True,
    )

    random_fn = Mock(return_value=0.75)

    delay = calculate_backoff(
        2,
        policy,
        random_fn=random_fn,
    )

    random_fn.assert_called_once_with(0.0, 2.0)

    assert delay == 0.75


@pytest.mark.parametrize("attempt", [-1, 0, 4])
def test_invalid_attempt_number(policy, attempt):
    """Reject invalid attempt numbers."""

    with pytest.raises(ValueError):
        calculate_backoff(attempt, policy)


@pytest.mark.parametrize("attempt", [True, "1", 1.5])
def test_invalid_attempt_type(policy, attempt):
    """Reject invalid attempt types."""

    with pytest.raises(TypeError):
        calculate_backoff(attempt, policy)


def test_invalid_delay_configuration():
    """Reject an initial delay above the maximum."""

    with pytest.raises(ValidationError):
        RetryConfig(
            max_attempts=3,
            initial_delay_seconds=10.0,
            max_delay_seconds=5.0,
            backoff_multiplier=2.0,
            jitter_enabled=False,
        )


def test_success_on_first_attempt(policy):
    """Verify successful operations execute once."""

    mock_sleep = Mock()
    operation = Mock(return_value="success")

    @retry(
        safe_to_repeat=True,
        policy=policy,
        sleep_fn=mock_sleep,
    )
    def execute():
        return operation()

    assert execute() == "success"

    operation.assert_called_once_with()
    mock_sleep.assert_not_called()


def test_recovery_after_transient_failure(policy):
    """Verify successful recovery after two failures."""

    mock_sleep = Mock()

    operation = Mock(
        side_effect=[
            DatabaseConnectionError(),
            DatabaseConnectionError(),
            "success",
        ]
    )

    @retry(
        safe_to_repeat=True,
        policy=policy,
        sleep_fn=mock_sleep,
    )
    def execute():
        return operation()

    assert execute() == "success"
    assert operation.call_count == 3

    assert mock_sleep.call_args_list == [
        call(1.0),
        call(2.0),
    ]


@pytest.mark.parametrize(
    "exception_type",
    [
        SchemaValidationError,
        InvalidLeadTimeError,
    ],
)
def test_permanent_failure(
    policy,
    exception_type,
):
    """Verify permanent failures are never retried."""

    mock_sleep = Mock()

    operation = Mock(side_effect=exception_type())

    @retry(
        safe_to_repeat=True,
        policy=policy,
        sleep_fn=mock_sleep,
    )
    def execute():
        operation()

    with pytest.raises(exception_type):
        execute()

    assert operation.call_count == 1

    mock_sleep.assert_not_called()


def test_unsafe_operation(policy):
    """Verify retryable errors cannot repeat unsafe operations."""

    mock_sleep = Mock()

    operation = Mock(side_effect=DatabaseConnectionError())

    @retry(
        safe_to_repeat=False,
        policy=policy,
        sleep_fn=mock_sleep,
    )
    def execute():
        operation()

    with pytest.raises(DatabaseConnectionError):
        execute()

    assert operation.call_count == 1

    mock_sleep.assert_not_called()


def test_retry_exhaustion(policy):
    """Verify retries stop at the configured attempt limit."""

    mock_sleep = Mock()

    operation = Mock(side_effect=DatabaseConnectionError())

    @retry(
        safe_to_repeat=True,
        policy=policy,
        sleep_fn=mock_sleep,
    )
    def execute():
        operation()

    with pytest.raises(DatabaseConnectionError):
        execute()

    assert operation.call_count == 3

    assert mock_sleep.call_count == 2


def test_unexpected_exception(policy):
    """Verify unexpected programming errors propagate immediately."""

    mock_sleep = Mock()

    operation = Mock(side_effect=RuntimeError("Unexpected failure."))

    @retry(
        safe_to_repeat=True,
        policy=policy,
        sleep_fn=mock_sleep,
    )
    def execute():
        operation()

    with pytest.raises(RuntimeError):
        execute()

    assert operation.call_count == 1

    mock_sleep.assert_not_called()


def test_function_metadata_preserved(policy):
    """Verify that the decorator preserves function metadata."""

    @retry(
        safe_to_repeat=True,
        policy=policy,
    )
    def fetch_sales():
        """Fetch historical sales records."""

        return 100

    assert fetch_sales.__name__ == "fetch_sales"
    assert fetch_sales.__doc__ == "Fetch historical sales records."


def test_retry_counter_resets_between_calls(policy):
    """Verify independent retry budgets across function calls."""
    sleep_mock = MagicMock()

    operation = MagicMock(
        side_effect=[
            DatabaseConnectionError("Temporary outage on request A"),
            "First request successful",
            DatabaseConnectionError("Temporary outage on request B"),
            "Second request successful",
        ]
    )

    @retry(
        policy=policy,
        safe_to_repeat=True,
        sleep_fn=sleep_mock,
    )
    def fetch_sales_data():
        return operation()

    first_result = fetch_sales_data()
    second_result = fetch_sales_data()

    assert first_result == "First request successful"
    assert second_result == "Second request successful"
    assert operation.call_count == 4
    assert sleep_mock.call_count == 2
    assert sleep_mock.call_args_list == [
        call(1.0),
        call(1.0),
    ]
