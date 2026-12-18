"""Smoke-test pipeline execution tracking using simulated data."""

import json
import os
from time import sleep

from retailpulse.core.config import get_config
from retailpulse.core.paths import LOGS_DIR
from retailpulse.core.tracking import (
    PipelineTracker,
    track_pipeline,
)


@track_pipeline("simulated_sales_etl")
def run_sales_pipeline(
    tracker: PipelineTracker,
    total_records: int,
) -> str:
    """Simulate a successful retail sales ETL pipeline."""

    with tracker.stage("ingestion") as stage:
        sleep(0.3)

        stage.records_read = total_records
        stage.records_written = total_records

    with tracker.stage("validation") as stage:
        sleep(0.2)

        rejected_records = int(total_records * 0.025)
        valid_records = total_records - rejected_records

        stage.records_read = total_records
        stage.records_rejected = rejected_records
        stage.records_written = valid_records

    with tracker.stage("transformation") as stage:
        sleep(0.4)

        stage.records_read = valid_records
        stage.records_written = valid_records

    with tracker.stage("warehouse_load") as stage:
        sleep(0.2)

        stage.records_read = valid_records
        stage.records_written = valid_records

    return tracker.execution_id


@track_pipeline("simulated_failed_etl")
def run_failed_pipeline(
    tracker: PipelineTracker,
) -> None:
    """Simulate a pipeline failure."""

    with tracker.stage("ingestion") as stage:
        stage.records_read = 10000
        stage.records_written = 10000

    with tracker.stage("validation"):
        raise ValueError("Simulated invalid sales schema.")


def verify_execution(execution_id: str) -> None:
    """Verify structured logs for a specific execution."""

    log_file = LOGS_DIR / f"retailpulse-{os.getpid()}.log"

    with log_file.open("r", encoding="utf-8") as file:
        records = [json.loads(line) for line in file if line.strip()]

    execution_records = [
        record for record in records if record.get("execution_id") == execution_id
    ]

    events = [record.get("event") for record in execution_records]

    if events.count("pipeline_started") != 1:
        raise AssertionError("Invalid pipeline start count.")

    if events.count("pipeline_completed") != 1:
        raise AssertionError("Invalid pipeline completion count.")

    if events.count("stage_completed") != 4:
        raise AssertionError("Expected four completed stages.")

    if events.count("stage_started") != 4:
        raise AssertionError("Expected four stage starts.")

    if len(execution_records) != 10:
        raise AssertionError("Expected ten execution events.")

    validation_record = next(
        record
        for record in execution_records
        if (
            record.get("stage_name") == "validation"
            and record.get("event") == "stage_completed"
        )
    )

    if validation_record["records_read"] != 100000:
        raise AssertionError("Incorrect input record count.")

    if validation_record["records_rejected"] != 2500:
        raise AssertionError("Incorrect rejected record count.")

    if validation_record["records_written"] != 97500:
        raise AssertionError("Incorrect output record count.")

    if validation_record["rejection_rate_pct"] != 2.5:
        raise AssertionError("Incorrect rejection rate.")

    print("\n[VALIDATION STAGE JSON]\n")

    print(
        json.dumps(
            validation_record,
            indent=4,
        )
    )

    print(f"\nExecution events: {len(execution_records)}")


def main() -> None:
    """Execute pipeline tracking smoke tests."""

    print("=" * 60)
    print("RETAILPULSE AI - PIPELINE TRACKING CHECK")
    print("=" * 60)

    if not get_config().logging.file_enabled:
        raise RuntimeError("File logging must be enabled for this smoke test.")

    print("\n[TEST 1: SUCCESSFUL PIPELINE]\n")

    execution_id = run_sales_pipeline(
        total_records=100000,
    )

    print(f"\nExecution ID: {execution_id}")

    verify_execution(execution_id)

    print("\n[TEST 2: EXECUTION ID UNIQUENESS]\n")

    second_id = run_sales_pipeline(
        total_records=50000,
    )

    if execution_id == second_id:
        raise AssertionError("Duplicate execution IDs detected.")

    print(f"First execution:  {execution_id}")
    print(f"Second execution: {second_id}")
    print("Execution IDs are unique.")

    print("\n[TEST 3: FAILURE PROPAGATION]\n")

    try:
        run_failed_pipeline()

    except ValueError as error:
        if str(error) != "Simulated invalid sales schema.":
            raise

        print(f"Expected failure captured: {error}")

    else:
        raise AssertionError("Pipeline failure was incorrectly suppressed.")

    print("\n" + "=" * 60)
    print("PIPELINE TRACKING VALIDATION SUCCESSFUL")
    print("=" * 60)


if __name__ == "__main__":
    main()
