"""Configurable data quality rule evaluation for RetailPulse AI."""

import math
import operator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Self

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from retailpulse.core.exceptions import (
    ConfigurationError,
    DataQualityError,
)
from retailpulse.core.paths import PROJECT_ROOT

QUALITY_FILE = PROJECT_ROOT / "configs" / "quality" / "m5_quality.yaml"

OPERATORS = {
    "eq": operator.eq,
    "ne": operator.ne,
    "gt": operator.gt,
    "ge": operator.ge,
    "lt": operator.lt,
    "le": operator.le,
}


class QualityRule(BaseModel):
    """Define one configurable data quality requirement."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
    )

    rule_id: str = Field(pattern=r"^DQ-\d{3}$")
    description: str = Field(min_length=1)

    metric: str = Field(pattern=r"^[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*$")

    operator: Literal["eq", "ne", "gt", "ge", "lt", "le"]

    threshold: int | float

    severity: Literal["WARNING", "FAIL"]


class QualityConfig(BaseModel):
    """Define a collection of dataset quality rules."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    version: str = Field(min_length=1)
    dataset: str = Field(min_length=1)
    rules: list[QualityRule] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_rule_ids(self) -> Self:
        """Reject duplicate quality rule identifiers."""

        identifiers = [rule.rule_id for rule in self.rules]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Duplicate data quality rule IDs.")

        return self


@dataclass(frozen=True, slots=True)
class QualityResult:
    """Store the outcome of an individual quality rule."""

    rule_id: str
    description: str
    metric: str
    actual: int | float
    operator: str
    threshold: int | float
    status: Literal["PASS", "WARNING", "FAIL"]


def load_quality_config(
    path: Path = QUALITY_FILE,
) -> QualityConfig:
    """Load and validate the data quality configuration."""

    try:
        content = path.read_text(encoding="utf-8")

        raw_config = yaml.safe_load(content)

        return QualityConfig.model_validate(raw_config)

    except (
        OSError,
        UnicodeError,
        yaml.YAMLError,
        ValidationError,
    ) as error:
        raise ConfigurationError(
            f"Unable to load quality configuration: {path.name}"
        ) from error


def resolve_metric(
    profiles: dict[str, Any],
    metric: str,
) -> int | float:
    """Retrieve a numeric metric from a profiling report."""

    section, name = metric.split(".", maxsplit=1)

    try:
        value = profiles[section][name]
    except (KeyError, TypeError) as error:
        raise DataQualityError(
            f"Required quality metric is missing: {metric}"
        ) from error

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DataQualityError(f"Quality metric must be numeric: {metric}")

    if not math.isfinite(value):
        raise DataQualityError(f"Quality metric must be finite: {metric}")

    return value


def evaluate_rule(
    rule: QualityRule,
    profiles: dict[str, Any],
) -> QualityResult:
    """Evaluate a single quality rule."""

    actual = resolve_metric(
        profiles,
        rule.metric,
    )

    comparison = OPERATORS[rule.operator]

    passed = comparison(actual, rule.threshold)

    return QualityResult(
        rule_id=rule.rule_id,
        description=rule.description,
        metric=rule.metric,
        actual=actual,
        operator=rule.operator,
        threshold=rule.threshold,
        status="PASS" if passed else rule.severity,
    )


def evaluate_quality(
    config: QualityConfig,
    profiles: dict[str, Any],
) -> list[QualityResult]:
    """Evaluate every configured quality rule."""

    return [evaluate_rule(rule, profiles) for rule in config.rules]


def summarize_quality(
    results: list[QualityResult],
) -> dict[str, int | str]:
    """Calculate the overall dataset quality status."""

    if not results:
        raise DataQualityError("Cannot assess quality without rule results.")

    passed = sum(result.status == "PASS" for result in results)

    warnings = sum(result.status == "WARNING" for result in results)

    failures = sum(result.status == "FAIL" for result in results)

    if failures:
        overall_status = "FAIL"
    elif warnings:
        overall_status = "WARNING"
    else:
        overall_status = "PASS"

    return {
        "total_rules": len(results),
        "passed": passed,
        "warnings": warnings,
        "failures": failures,
        "overall_status": overall_status,
    }


def enforce_quality(
    results: list[QualityResult],
) -> None:
    """Block downstream processing when critical rules fail."""

    if not results:
        raise DataQualityError("Cannot enforce quality without rule results.")

    failed_rules = [result.rule_id for result in results if result.status == "FAIL"]

    if failed_rules:
        raise DataQualityError(
            "Critical data quality failures: " + ", ".join(failed_rules)
        )
