# RetailPulse AI — Data Profiling Report

| Property | Details |
| --- | --- |
| Project | RetailPulse AI |
| Project ID | NSR-2026-047 |
| Client | NorthStar Retail (simulated) |
| Dataset | M5 Forecasting — Accuracy |
| Report version | 1.0 |
| Prepared by | Ayush Debnath |
| Report date | 2026-12-18 |
| Processing engine | DuckDB 2.0.1 |
| Status | Initial profiling completed |

## 1. Executive summary

The initial profiling exercise assessed historical sales,
calendar information and weekly selling prices across 3,049
products and 10 stores in three US states.

The analytical pipeline processed approximately 59.18 million
daily product-store observations representing 66.93 million
units sold.

Estimated historical revenue totals USD 191.58 million,
with an estimated volume-weighted average selling price
of USD 2.8625.

The datasets demonstrate strong structural consistency.
Substantial sales sparsity and incomplete price coverage
require additional investigation before demand forecasting
and inventory optimization.

## 2. Scope and methodology

The profiling exercise examined the following sources:

- sales_train_evaluation.csv
- calendar.csv
- sell_prices.csv

The validation sales file was excluded from aggregation
because its historical observations overlap with the
evaluation dataset.

DuckDB was used to execute parameterized analytical SQL
queries against the original Bronze-layer CSV files.

Daily sales columns were transformed into long format
during query execution.

Calendar and selling price information were associated
using left joins with preliminary key uniqueness checks
and post-join row-count reconciliation.

Processing duration was approximately 99.58 seconds
on the local development environment.

## 3. Dataset overview

| Metric | Result |
| --- | ---: |
| Unique products | 3,049 |
| Unique stores | 10 |
| Unique states | 3 |
| Departments | 7 |
| Categories | 3 |
| Product-store combinations | 30,490 |
| Historical sales days | 1,941 |
| Daily sales observations | 59,181,090 |
| Weekly selling price records | 6,841,121 |

## 4. Geographic distribution

| State | Products | Stores | Product-store series |
| --- | ---: | ---: | ---: |
| California | 3,049 | 4 | 12,196 |
| Texas | 3,049 | 3 | 9,147 |
| Wisconsin | 3,049 | 3 | 9,147 |

California accounts for 40% of the product-store series.

Geographic revenue and demand contributions require
separate sales aggregation.

## 5. Calendar completeness

| Metric | Result |
| --- | ---: |
| Total calendar days | 1,969 |
| Unique dates | 1,969 |
| Unique day identifiers | 1,969 |
| Retail weeks | 282 |
| Earliest calendar date | 2011-01-29 |
| Latest calendar date | 2016-06-19 |
| Missing calendar dates | 0 |
| Missing or invalid dates | 0 |
| Event days | 162 |
| Secondary event days | 5 |

The calendar contains 28 additional days beyond the
historical sales column count, consistent with the
forecasting horizon.

Calendar continuity checks identified no missing dates
within the observed date range.

## 6. Historical sales profile

| Metric | Result |
| --- | ---: |
| Daily observations | 59,181,090 |
| Total units sold | 66,927,173 |
| Zero-sales observations | 40,241,819 |
| Positive-sales observations | 18,939,271 |
| Invalid sales cells | 0 |
| Zero-sales percentage | 68.00% |
| High-zero-frequency series | 11,664 |
| High-zero-frequency series percentage | 38.26% |

A preliminary screening threshold of 80% zero-sales
observations was applied to individual product-store series.

Approximately 38.26% of series exceed or meet this threshold.

Product lifecycle and availability effects must be assessed
before formal intermittent-demand classification.

## 7. Selling price distribution

All monetary values are expressed in USD.

| Statistic | Price |
| --- | ---: |
| Minimum | 0.01 |
| 25th percentile | 2.18 |
| Median | 3.47 |
| Mean | 4.411 |
| 75th percentile | 5.84 |
| 95th percentile | 10.98 |
| 99th percentile | 17.92 |
| Maximum | 107.32 |

The distribution suggests positive skewness.

Extreme prices should be investigated within their
respective product categories before applying outlier
treatment.

No missing, invalid, zero or negative prices were identified
among the existing weekly selling price records.

## 8. Price coverage and referential integrity

| Metric | Result |
| --- | ---: |
| Missing calendar week relationships | 0 |
| Daily observations without prices | 12,299,413 |
| Missing daily price coverage | 20.78% |
| Positive sales without usable prices | 0 |
| Units sold with valid prices | 66,927,173 |
| Unit-weighted price coverage | 100.00% |

All observed positive sales had corresponding valid
selling prices.

Missing daily price relationships occurred exclusively
among zero-sales observations.

These gaps may reflect product introduction dates,
discontinuation, assortment changes or unavailable products.

Further investigation is required before assigning causes.

### 8.1 Sales sparsity sensitivity

| Population | Zero-sales percentage |
| --- | ---: |
| All observations | 68.00% |
| Observations with recorded prices | 59.60% |

The difference of 8.40 percentage points demonstrates
the sensitivity of sparsity measurements to price coverage.

Recorded price availability will be investigated as a
potential product availability indicator.

## 9. Estimated commercial performance

| Metric | Result |
| --- | ---: |
| Total units sold | 66,927,173 |
| Estimated revenue | $191,577,546.04 |
| Estimated volume-weighted ASP | $2.8625 |
| Mean recorded weekly price | $4.4110 |

Estimated revenue was calculated by multiplying daily
units sold by the corresponding weekly average selling price.

Estimated ASP was calculated by dividing estimated revenue
by the total number of units associated with valid prices.

These figures represent analytical estimates for the M5
sample. Actual transaction-level revenue and accounting
records are unavailable.

## 10. Initial risk assessment

| Risk | Priority | Recommended action |
| --- | --- | --- |
| High zero-sales frequency | High | Investigate availability and intermittent demand |
| Missing price relationships | High | Profile product lifecycle and price coverage |
| Extreme selling prices | Medium | Conduct category-level outlier analysis |
| Duplicate source keys | Low | Maintain automated uniqueness checks |
| Calendar discontinuity | Low | Maintain calendar continuity checks |
| Unobserved inventory availability | High | Document assumptions and evaluate sensitivity |
| Forecasting leakage | High | Enforce chronological feature availability |

## 11. Recommendations

1. Establish automated row-level data quality checks.
2. Validate product hierarchy and store-state consistency.
3. Investigate product introduction and discontinuation dates.
4. Evaluate zero-sales behaviour during active selling periods.
5. Conduct category-level price distribution analysis.
6. Establish forecasting baselines using chronological backtests.
7. Evaluate intermittent-demand forecasting methods.
8. Preserve missing prices until their business meaning is understood.
9. Reconcile sales quantities before and after enrichment joins.

## 12. Limitations

The source dataset does not directly provide inventory levels,
lost sales, actual stockout events, supplier lead times,
procurement costs or randomized promotional assignments.

Price observations represent weekly averages.

Historical sales measure observed purchases and may
underestimate unconstrained customer demand.

The initial profiling exercise does not establish complete
row-level compliance with all source contracts.

## 13. Reproducibility

The profiling report can be regenerated from the verified
Bronze-layer source files using the project environment.

Execution command:

    uv run --locked python scripts/profile_m5.py

Generated machine-readable report:

    artifacts/profiling/m5_overview.json

The generated JSON report is excluded from version control.
The reviewed findings are maintained in this document.

## 14. Readiness decision

Approved for continued exploratory analysis and automated
data quality assessment.

Forecasting model development and operational inventory
recommendations remain subject to additional data quality,
availability and leakage evaluations.