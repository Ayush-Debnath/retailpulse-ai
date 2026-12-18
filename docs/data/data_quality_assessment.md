# RetailPulse AI — Data Quality Assessment

| Property | Details |
| --- | --- |
| Project | RetailPulse AI |
| Project ID | NSR-2026-047 |
| Client | NorthStar Retail (simulated) |
| Dataset | M5 Forecasting — Accuracy |
| Assessment version | 1.0 |
| Quality configuration | 1.1 |
| Assessment date | 2026-12-18 |
| Prepared by | Ayush Debnath |
| Overall status | WARNING |
| Downstream processing | Permitted |

## 1. Executive summary

An automated data quality assessment was conducted across
historical retail sales, calendar records, selling prices
and product hierarchy information.

The assessment evaluated 21 configurable quality rules
covering structural integrity, completeness, validity,
uniqueness and cross-dataset consistency.

Nineteen checks passed, two generated non-blocking warnings
and no critical quality failures were identified.

The dataset is approved for continued analytical processing
subject to the documented limitations and investigation
requirements.

## 2. Assessment scope

| Metric | Observed value |
| --- | ---: |
| Products | 3,049 |
| Stores | 10 |
| States | 3 |
| Product-store combinations | 30,490 |
| Daily sales observations | 59,181,090 |
| Weekly selling price records | 6,841,121 |
| Historical units sold | 66,927,173 |

The assessment used DuckDB analytical queries and
configuration-driven Python validation.

A fresh profiling report was generated before quality
rule evaluation.

## 3. Quality classification

| Status | Interpretation | Pipeline action |
| --- | --- | --- |
| PASS | Requirement satisfied | Continue |
| WARNING | Investigation required | Continue with diagnostics |
| FAIL | Critical requirement violated | Block processing |

Any critical failure takes precedence over warning and
passing results.

Missing or invalid quality measurements also block
successful assessment.

## 4. Assessment results

| Rule | Requirement | Result |
| --- | --- | --- |
| DQ-001 | Sales dataset contains records | PASS |
| DQ-002 | Unique product-store combinations | PASS |
| DQ-003 | Populated sales keys | PASS |
| DQ-004 | Continuous calendar dates | PASS |
| DQ-005 | Valid calendar dates | PASS |
| DQ-006 | Unique selling price keys | PASS |
| DQ-007 | Populated selling price keys | PASS |
| DQ-008 | Recorded prices populated | PASS |
| DQ-009 | Recorded prices numeric | PASS |
| DQ-010 | No negative selling prices | PASS |
| DQ-011 | No zero selling prices | PASS |
| DQ-012 | Valid non-negative sales quantities | PASS |
| DQ-013 | Calendar week relationships | PASS |
| DQ-014 | Valid prices for positive sales | PASS |
| DQ-015 | Zero-sales frequency threshold | WARNING |
| DQ-016 | Missing price coverage threshold | WARNING |
| DQ-017 | Populated hierarchy identifiers | PASS |
| DQ-018 | Unique sales series identifiers | PASS |
| DQ-019 | Consistent product hierarchy | PASS |
| DQ-020 | Consistent department hierarchy | PASS |
| DQ-021 | Consistent store-state assignments | PASS |

## 5. Warning assessment

### 5.1 DQ-015 — Elevated zero-sales frequency

Observed value: 68.00%

Configured threshold: 60.00%

Severity: WARNING

Approximately 40.24 million daily observations contain
zero recorded sales.

Potential contributing factors include:

- Intermittent customer demand
- Product introduction dates
- Product discontinuation
- Temporary product unavailability
- Stockout-related demand censoring

Recommended actions:

- Investigate product lifecycle effects.
- Calculate sales sparsity during active selling periods.
- Evaluate demand intermittency by product and store.
- Benchmark forecasting approaches suitable for sparse demand.
- Avoid interpreting every zero-sales observation as zero demand.

### 5.2 DQ-016 — Missing daily price coverage

Observed value: 20.78%

Configured threshold: 10.00%

Severity: WARNING

A total of 12,299,413 daily observations have no corresponding
recorded selling price.

All positive sales observations have valid associated prices.

The observed price gaps therefore do not exclude any recorded
sold units from the current estimated revenue calculation.

Recommended actions:

- Investigate the relationship between price coverage and
  product availability.
- Preserve missing prices during initial transformation.
- Introduce explicit price availability indicators.
- Prevent automatic replacement of missing prices with zero.
- Continue monitoring positive sales without valid prices.

The warning thresholds are provisional analytical screening
criteria and remain subject to review.

## 6. Hierarchy integrity

| Metric | Violations |
| --- | ---: |
| Blank hierarchy identifiers | 0 |
| Duplicate sales series IDs | 0 |
| Product hierarchy conflicts | 0 |
| Department hierarchy conflicts | 0 |
| Store-state conflicts | 0 |

The observed hierarchy supports the development of consistent
product, department, category, store and state dimensions.

## 7. Revenue integrity

| Metric | Value |
| --- | ---: |
| Total units sold | 66,927,173 |
| Units with valid selling prices | 66,927,173 |
| Positive sales without usable prices | 0 |
| Estimated revenue | $191,577,546.04 |
| Estimated volume-weighted ASP | $2.8625 |

Revenue calculations use weekly average selling prices.
Transaction-level financial reconciliation remains outside
the available dataset scope.

## 8. Automated safeguards

The implementation includes:

- YAML-defined quality rules.
- Pydantic configuration validation.
- Configurable comparison operators.
- Duplicate rule identifier detection.
- Missing measurement rejection.
- Non-finite numeric measurement rejection.
- Critical failure precedence.
- SQL-based hierarchy integrity checks.
- Fresh profiling before quality evaluation.
- Stale report removal.
- Profiling timeout protection.
- Structured error logging.
- Machine-readable JSON results.
- Non-zero process exit codes for blocking failures.

## 9. Known limitations

- Actual inventory availability is unavailable.
- Stockout events cannot be conclusively identified.
- Missing selling prices require contextual investigation.
- Zero-sales observations may contain censored demand.
- Weekly average prices limit transaction-level accuracy.
- Concurrent executions require isolated report locations.
- The current rules do not cover every conceivable source
  data anomaly.

## 10. Reproducibility

Quality assessment command:

    uv run --locked python scripts/check_data_quality.py

Configuration:

    configs/quality/m5_quality.yaml

Profiling output:

    artifacts/profiling/m5_overview.json

Quality output:

    artifacts/quality/m5_quality.json

Generated reports are excluded from version control.

## 11. Readiness decision

The current dataset is approved for Bronze-to-Silver
transformation, dimensional modelling and exploratory
analytical development.

Both warning conditions must remain visible during
downstream processing.

Production forecasting and operational inventory decisions
require additional feature validation, statistical evaluation,
business acceptance testing and operational safeguards.