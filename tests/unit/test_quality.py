"""Unit tests for configurable data quality assessment."""

import pytest
from pydantic import ValidationError

from retailpulse.core.exceptions import (
    ConfigurationError,
    DataQualityError,
)
from retailpulse.validation.quality import (
    QualityConfig,
    QualityRule,
    enforce_quality,
    evaluate_quality,
    evaluate_rule,
    load_quality_config,
    resolve_metric,
    summarize_quality,
)


def test_negative_prices_block_pipeline() -> None:
    """Verify critical price rule failure blocks pipeline execution."""

    rule = QualityRule(
        rule_id="DQ-010",
        description="Negative prices are prohibited",
        metric="prices.negative_prices",
        operator="eq",
        threshold=0,
        severity="FAIL",
    )

    profiles = {
        "prices": {
            "negative_prices": 5,
        }
    }

    result = evaluate_rule(rule, profiles)

    assert result.status == "FAIL"
    assert result.actual == 5
    assert result.rule_id == "DQ-010"

    with pytest.raises(DataQualityError, match="DQ-010"):
        enforce_quality([result])


def test_high_zero_sales_allows_processing() -> None:
    """Verify warning-level zero-sales threshold allows processing."""

    rule = QualityRule(
        rule_id="DQ-015",
        description="Investigate elevated zero-sales frequency",
        metric="daily_sales.zero_pct",
        operator="le",
        threshold=60.0,
        severity="WARNING",
    )

    profiles = {
        "daily_sales": {
            "zero_pct": 68.0,
        }
    }

    result = evaluate_rule(rule, profiles)

    assert result.status == "WARNING"
    assert result.actual == 68.0
    assert result.rule_id == "DQ-015"

    enforce_quality([result])


def test_load_quality_configuration() -> None:
    """Verify the committed quality configuration."""

    config = load_quality_config()

    assert config.version == "1.1"
    assert config.dataset == "m5-forecasting-accuracy"
    assert len(config.rules) == 21

    identifiers = [rule.rule_id for rule in config.rules]

    assert len(identifiers) == len(set(identifiers))


@pytest.mark.parametrize(
    ("comparison", "actual", "threshold", "expected"),
    [
        ("eq", 10, 10, "PASS"),
        ("eq", 11, 10, "FAIL"),
        ("ne", 11, 10, "PASS"),
        ("gt", 11, 10, "PASS"),
        ("gt", 10, 10, "FAIL"),
        ("ge", 10, 10, "PASS"),
        ("lt", 9, 10, "PASS"),
        ("lt", 10, 10, "FAIL"),
        ("le", 10, 10, "PASS"),
    ],
)
def test_comparison_operators(
    comparison,
    actual,
    threshold,
    expected,
) -> None:
    """Verify configurable comparison operators."""

    rule = QualityRule(
        rule_id="DQ-100",
        description="Synthetic comparison",
        metric="sales.value",
        operator=comparison,
        threshold=threshold,
        severity="FAIL",
    )

    result = evaluate_rule(
        rule,
        {"sales": {"value": actual}},
    )

    assert result.status == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        "100",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_metric_values(value) -> None:
    """Reject unavailable or invalid numerical measurements."""

    with pytest.raises(DataQualityError):
        resolve_metric(
            {"sales": {"value": value}},
            "sales.value",
        )


def test_missing_metric() -> None:
    """Prevent missing measurements from silently passing."""

    with pytest.raises(DataQualityError, match="missing"):
        resolve_metric(
            {"sales": {}},
            "sales.total_rows",
        )


def test_duplicate_rule_ids() -> None:
    """Reject duplicate quality rule identifiers."""

    rule = QualityRule(
        rule_id="DQ-100",
        description="Synthetic rule",
        metric="sales.value",
        operator="eq",
        threshold=0,
        severity="FAIL",
    )

    with pytest.raises(ValidationError):
        QualityConfig(
            version="1.0",
            dataset="synthetic",
            rules=[rule, rule],
        )


def test_empty_results_rejected() -> None:
    """Prevent an empty assessment from passing."""

    with pytest.raises(DataQualityError):
        summarize_quality([])

    with pytest.raises(DataQualityError):
        enforce_quality([])


def test_missing_quality_file(tmp_path) -> None:
    """Translate missing YAML configuration into a domain error."""

    with pytest.raises(ConfigurationError):
        load_quality_config(tmp_path / "missing.yaml")


def test_invalid_quality_yaml(tmp_path) -> None:
    """Reject malformed quality configurations."""

    path = tmp_path / "broken.yaml"

    path.write_text(
        "rules: [invalid",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_quality_config(path)


@pytest.mark.parametrize(
    ("critical_value", "warning_value", "expected"),
    [
        (0, 0, "PASS"),
        (0, 1, "WARNING"),
        (1, 0, "FAIL"),
        (1, 1, "FAIL"),
    ],
)
def test_quality_status_precedence(
    critical_value,
    warning_value,
    expected,
) -> None:
    """Verify that critical failures take precedence."""

    config = QualityConfig(
        version="1.0",
        dataset="synthetic",
        rules=[
            QualityRule(
                rule_id="DQ-100",
                description="Critical rule",
                metric="sales.critical",
                operator="eq",
                threshold=0,
                severity="FAIL",
            ),
            QualityRule(
                rule_id="DQ-101",
                description="Warning rule",
                metric="sales.warning",
                operator="eq",
                threshold=0,
                severity="WARNING",
            ),
        ],
    )

    profiles = {
        "sales": {
            "critical": critical_value,
            "warning": warning_value,
        }
    }

    results = evaluate_quality(config, profiles)

    summary = summarize_quality(results)

    assert summary["overall_status"] == expected
    assert summary["total_rules"] == 2
