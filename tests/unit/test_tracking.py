"""Unit tests for pipeline execution tracking."""

from unittest.mock import MagicMock
from uuid import UUID

import pytest

from retailpulse.core import tracking
from retailpulse.core.exceptions import SchemaValidationError
from retailpulse.core.tracking import (
    PipelineTracker,
    StageMetrics,
    track_pipeline,
)


@pytest.fixture
def pipeline_logger(monkeypatch):
    """Replace the tracking logger with a controlled mock."""

    mock_logger = MagicMock()

    monkeypatch.setattr(
        tracking,
        "get_logger",
        lambda *args, **kwargs: mock_logger,
    )

    return mock_logger


@pytest.fixture
def tracker(pipeline_logger):
    """Create an isolated pipeline tracker."""

    return PipelineTracker("sales_etl")


def test_stage_metrics_defaults():
    """Verify initial stage counters."""

    metrics = StageMetrics()

    assert metrics.records_read == 0
    assert metrics.records_written == 0
    assert metrics.records_rejected == 0


def test_stage_metrics_calculation():
    """Verify throughput and rejection rate calculations."""

    metrics = StageMetrics(
        records_read=100_000,
        records_written=97_500,
        records_rejected=2_500,
    )

    result = metrics.to_dict(5.0)

    assert result["records_read"] == 100_000
    assert result["records_written"] == 97_500
    assert result["records_rejected"] == 2_500

    assert result["throughput_rps"] == pytest.approx(20_000.0)
    assert result["rejection_rate_pct"] == pytest.approx(2.5)


def test_zero_duration():
    """Prevent division by zero when calculating throughput."""

    metrics = StageMetrics(
        records_read=100,
        records_written=100,
    )

    result = metrics.to_dict(0.0)

    assert result["throughput_rps"] is None


def test_zero_records():
    """Verify metrics for an empty input dataset."""

    metrics = StageMetrics()

    result = metrics.to_dict(5.0)

    assert result["throughput_rps"] == 0.0
    assert result["rejection_rate_pct"] is None


def test_aggregation_metrics():
    """Allow legitimate many-to-one transformations."""

    metrics = StageMetrics(
        records_read=100_000,
        records_written=500,
        records_rejected=0,
    )

    result = metrics.to_dict(10.0)

    assert result["records_written"] == 500
    assert result["rejection_rate_pct"] == 0.0


def test_expansion_metrics():
    """Allow legitimate one-to-many transformations."""

    metrics = StageMetrics(
        records_read=100,
        records_written=500,
        records_rejected=0,
    )

    result = metrics.to_dict(2.0)

    assert result["records_written"] == 500


@pytest.mark.parametrize(
    "field",
    [
        "records_read",
        "records_written",
        "records_rejected",
    ],
)
def test_negative_record_counts(field):
    """Reject negative record counts."""

    with pytest.raises(ValueError):
        metrics = StageMetrics()
        setattr(metrics, field, -1)
        metrics.to_dict(1.0)


@pytest.mark.parametrize("value", [True, False, 1.5, "100", None])
def test_invalid_record_types(value):
    """Reject non-integer record counts."""

    with pytest.raises(TypeError):
        metrics = StageMetrics()
        metrics.records_read = value
        metrics.to_dict(1.0)


def test_rejected_records_exceed_input():
    """Prevent impossible rejection counts."""

    with pytest.raises(ValueError):
        metrics = StageMetrics(
            records_read=100,
            records_written=90,
            records_rejected=150,
        )

        metrics.to_dict(1.0)


def test_pipeline_initialization(tracker):
    """Verify pipeline initialization."""

    assert tracker.pipeline_name == "sales_etl"

    execution_id = UUID(str(tracker.execution_id))

    assert execution_id.version == 4


def test_unique_execution_ids(pipeline_logger):
    """Verify independent execution identifiers."""

    first = PipelineTracker("sales_etl")
    second = PipelineTracker("sales_etl")

    assert first.execution_id != second.execution_id


@pytest.mark.parametrize("name", ["", " ", "   "])
def test_invalid_pipeline_name(name, pipeline_logger):
    """Reject empty pipeline names."""

    with pytest.raises(ValueError):
        PipelineTracker(name)


@pytest.mark.parametrize("name", ["", " ", "   "])
def test_invalid_stage_name(name, tracker):
    """Reject empty stage names."""

    with pytest.raises(ValueError), tracker.stage(name):
        pass


def test_successful_pipeline(tracker, pipeline_logger):
    """Verify successful pipeline lifecycle events."""

    with tracker.execution():
        pass

    events = [
        item.kwargs["extra"]["event"] for item in pipeline_logger.info.call_args_list
    ]

    assert events == [
        "pipeline_started",
        "pipeline_completed",
    ]

    completed = pipeline_logger.info.call_args.kwargs["extra"]

    assert completed["status"] == "SUCCESS"
    assert completed["pipeline_name"] == "sales_etl"
    assert completed["execution_id"] == tracker.execution_id
    assert completed["duration_seconds"] >= 0

    pipeline_logger.exception.assert_not_called()


def test_successful_stage(tracker, pipeline_logger):
    """Verify successful stage metrics and metadata."""

    with tracker.execution(), tracker.stage("validation") as metrics:
        metrics.records_read = 10_000
        metrics.records_written = 9_800
        metrics.records_rejected = 200

    events = [item.kwargs["extra"] for item in pipeline_logger.info.call_args_list]

    assert [event["event"] for event in events] == [
        "pipeline_started",
        "stage_started",
        "stage_completed",
        "pipeline_completed",
    ]

    completed = events[2]

    assert completed["stage_name"] == "validation"
    assert completed["status"] == "SUCCESS"

    assert completed["records_read"] == 10_000
    assert completed["records_written"] == 9_800
    assert completed["records_rejected"] == 200

    assert completed["rejection_rate_pct"] == pytest.approx(2.0)

    assert completed["execution_id"] == tracker.execution_id
    assert completed["duration_seconds"] >= 0

    pipeline_logger.exception.assert_not_called()


def test_pipeline_failure_propagation(tracker, pipeline_logger):
    """Verify pipeline failures propagate to the caller."""

    error = SchemaValidationError("Missing product_id column.")

    with pytest.raises(SchemaValidationError) as captured, tracker.execution():
        raise error

    assert captured.value is error

    pipeline_logger.exception.assert_called_once()

    failure = pipeline_logger.exception.call_args.kwargs["extra"]

    assert failure["event"] == "pipeline_failed"
    assert failure["status"] == "FAILED"
    assert failure["error_code"] == "RP-VAL-001"
    assert failure["retryable"] is False
    assert failure["execution_id"] == tracker.execution_id


def test_stage_failure_propagation(tracker, pipeline_logger):
    """Verify stage and pipeline failures share an execution ID."""

    error = SchemaValidationError("Missing sales_date column.")

    with (
        pytest.raises(SchemaValidationError) as captured,
        tracker.execution(),
        tracker.stage("validation"),
    ):
        raise error

    assert captured.value is error

    failures = [
        item.kwargs["extra"] for item in pipeline_logger.exception.call_args_list
    ]

    assert len(failures) == 2

    assert failures[0]["event"] == "stage_failed"
    assert failures[1]["event"] == "pipeline_failed"

    assert failures[0]["stage_name"] == "validation"

    for failure in failures:
        assert failure["status"] == "FAILED"
        assert failure["execution_id"] == tracker.execution_id
        assert failure["error_code"] == "RP-VAL-001"
        assert failure["retryable"] is False

    successful_events = [
        item.kwargs["extra"]["event"] for item in pipeline_logger.info.call_args_list
    ]

    assert "stage_completed" not in successful_events
    assert "pipeline_completed" not in successful_events


def test_unexpected_pipeline_failure(tracker, pipeline_logger):
    """Verify unexpected exceptions retain their original type."""

    error = ValueError("Unexpected internal failure.")

    with pytest.raises(ValueError) as captured, tracker.execution():
        raise error

    assert captured.value is error

    failure = pipeline_logger.exception.call_args.kwargs["extra"]

    assert failure["error_code"] == "RP-UNEXPECTED-001"
    assert failure["retryable"] is False
    assert failure["status"] == "FAILED"


def test_pipeline_decorator_return_value(pipeline_logger):
    """Verify decorated pipelines preserve return values."""

    @track_pipeline("sales_pipeline")
    def calculate_sales(tracker, price, quantity):
        return price * quantity

    result = calculate_sales(500, 10)

    assert result == 5_000


def test_pipeline_decorator_metadata(pipeline_logger):
    """Verify decorated functions retain their metadata."""

    @track_pipeline("sales_pipeline")
    def fetch_sales(tracker):
        """Fetch historical sales records."""

        return 100

    assert fetch_sales.__name__ == "fetch_sales"
    assert fetch_sales.__doc__ == "Fetch historical sales records."


def test_pipeline_decorator_unique_executions(pipeline_logger):
    """Verify each decorated invocation creates a fresh tracker."""

    @track_pipeline("sales_pipeline")
    def execute_pipeline(tracker):
        return tracker.execution_id

    first_execution = execute_pipeline()
    second_execution = execute_pipeline()

    assert first_execution != second_execution


def test_invalid_stage_metrics_fail_pipeline(tracker, pipeline_logger):
    """Verify impossible stage metrics raise ValueError and fail both stage and pipeline."""

    with (
        pytest.raises(ValueError),
        tracker.execution(),
        tracker.stage("validation") as metrics,
    ):
        metrics.records_read = 1_000
        metrics.records_written = 900
        metrics.records_rejected = 1_500

    failures = [
        item.kwargs["extra"] for item in pipeline_logger.exception.call_args_list
    ]

    assert [failure["event"] for failure in failures] == [
        "stage_failed",
        "pipeline_failed",
    ]
    assert failures[0]["execution_id"] == failures[1]["execution_id"]

    successful_events = [
        item.kwargs["extra"]["event"] for item in pipeline_logger.info.call_args_list
    ]

    assert "stage_completed" not in successful_events
    assert "pipeline_completed" not in successful_events
