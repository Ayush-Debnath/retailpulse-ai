"""Unit tests for repository quality enforcement."""

import pytest
from scripts.quality_check import (
    CoverageMetrics,
    QualityCheckError,
    enforce_coverage,
)


def test_healthy_coverage() -> None:
    """Allow submissions exceeding both statement and branch minimums."""
    metrics = CoverageMetrics(
        statements_total=1000,
        statements_covered=980,
        branches_total=100,
        branches_covered=90,
    )

    enforce_coverage(
        metrics,
        minimum_statement=85.0,
        minimum_branch=80.0,
    )


def test_low_statement_coverage() -> None:
    """Reject submissions whose statement coverage falls below minimum."""
    metrics = CoverageMetrics(
        statements_total=1000,
        statements_covered=700,
        branches_total=100,
        branches_covered=95,
    )

    with pytest.raises(QualityCheckError) as captured:
        enforce_coverage(
            metrics,
            minimum_statement=85.0,
            minimum_branch=80.0,
        )

    message = str(captured.value)
    assert "Statement coverage below required minimum." in message
    assert "Branch coverage below required minimum." not in message


def test_low_branch_coverage() -> None:
    """Reject submissions with high statement coverage but low branch coverage."""
    metrics = CoverageMetrics(
        statements_total=1000,
        statements_covered=990,
        branches_total=100,
        branches_covered=60,
    )

    with pytest.raises(QualityCheckError) as captured:
        enforce_coverage(
            metrics,
            minimum_statement=85.0,
            minimum_branch=80.0,
        )

    message = str(captured.value)
    assert "Branch coverage below required minimum." in message
    assert "Statement coverage below required minimum." not in message


def test_both_coverage_thresholds_fail() -> None:
    """Report both statement and branch failures when both miss minimums."""
    metrics = CoverageMetrics(
        statements_total=1000,
        statements_covered=600,
        branches_total=100,
        branches_covered=40,
    )

    with pytest.raises(QualityCheckError) as captured:
        enforce_coverage(
            metrics,
            minimum_statement=85.0,
            minimum_branch=80.0,
        )

    message = str(captured.value)
    assert "Statement coverage below required minimum." in message
    assert "Branch coverage below required minimum." in message


def test_exact_coverage_threshold() -> None:
    """Accept submissions sitting exactly on the minimum boundary."""
    metrics = CoverageMetrics(
        statements_total=1000,
        statements_covered=850,
        branches_total=100,
        branches_covered=80,
    )

    enforce_coverage(
        metrics,
        minimum_statement=85.0,
        minimum_branch=80.0,
    )


def test_zero_statements() -> None:
    """Reject reports containing zero executable statements."""
    metrics = CoverageMetrics(
        statements_total=0,
        statements_covered=0,
        branches_total=100,
        branches_covered=90,
    )

    with pytest.raises(QualityCheckError, match="no executable statements"):
        enforce_coverage(
            metrics,
            minimum_statement=85.0,
            minimum_branch=80.0,
        )


def test_zero_branches() -> None:
    """Reject reports containing zero branch measurements."""
    metrics = CoverageMetrics(
        statements_total=1000,
        statements_covered=950,
        branches_total=0,
        branches_covered=0,
    )

    with pytest.raises(QualityCheckError, match="no branch measurements"):
        enforce_coverage(
            metrics,
            minimum_statement=85.0,
            minimum_branch=80.0,
        )
