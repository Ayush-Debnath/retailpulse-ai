# RetailPulse AI — Data Dictionary

| Property | Details |
| --- | --- |
| Project | RetailPulse AI |
| Project ID | NSR-2026-047 |
| Dataset | M5 Forecasting — Accuracy |
| Version | 1.0 |
| Owner | Ayush Debnath |
| Last updated | 2026-12-18 |
| Data layer | Bronze |

## 1. Purpose

This document defines the source datasets, column semantics,
expected data types, analytical granularity and relationships
used throughout RetailPulse AI.

The dataset represents historical Walmart retail sales in the
United States.

Source:

https://www.kaggle.com/competitions/m5-forecasting-accuracy/data

The definitions below describe expected data contracts.
Full-dataset compliance will be assessed during profiling
and data quality validation.

## 2. Dataset inventory

| Dataset | Columns | Grain | Usage |
| --- | ---: | --- | --- |
| calendar.csv | 14 | Calendar day | Temporal features |
| sales_train_evaluation.csv | 1947 | Product-store | Primary sales history |
| sales_train_validation.csv | 1919 | Product-store | Historical reference |
| sell_prices.csv | 4 | Product-store-week | Price and revenue analysis |
| sample_submission.csv | 29 | Forecast submission series | Output reference |

## 3. Calendar

### 3.1 Source information

- File: calendar.csv
- Expected primary key: d
- Expected alternate key: date
- Granularity: One row per calendar day

### 3.2 Column definitions

| Column | Logical type | Nullable | Description |
| --- | --- | --- | --- |
| date | Date | No | Calendar date in YYYY-MM-DD format |
| wm_yr_wk | Integer | No | Walmart retail week identifier |
| weekday | String | No | Day name |
| wday | Integer | No | Weekday number, Saturday = 1 |
| month | Integer | No | Calendar month |
| year | Integer | No | Calendar year |
| d | String | No | Sequential M5 day identifier |
| event_name_1 | String | Yes | First associated event |
| event_type_1 | String | Yes | First event category |
| event_name_2 | String | Yes | Second associated event |
| event_type_2 | String | Yes | Second event category |
| snap_CA | Integer | No | California SNAP indicator |
| snap_TX | Integer | No | Texas SNAP indicator |
| snap_WI | Integer | No | Wisconsin SNAP indicator |

### 3.3 Expected validation rules

- Calendar dates must be unique.
- Day identifiers must be unique.
- Month must be between 1 and 12.
- Weekday number must be between 1 and 7.
- SNAP indicators must contain either 0 or 1.
- Missing event names are permitted on non-event days.
- Calendar dates should form a continuous sequence.

## 4. Historical sales

### 4.1 Source information

Primary source:

sales_train_evaluation.csv

Historical reference:

sales_train_validation.csv

Expected natural key within each file:

(item_id, store_id)

Expected alternate key:

id

Granularity: One product at one store with daily sales
represented across multiple columns.

### 4.2 Column definitions

| Column | Logical type | Nullable | Description |
| --- | --- | --- | --- |
| id | String | No | Unique sales series identifier |
| item_id | String | No | Product identifier |
| dept_id | String | No | Product department |
| cat_id | String | No | Product category |
| store_id | String | No | Store identifier |
| state_id | String | No | State identifier |
| d_N | Integer | No | Units sold on day N |

### 4.3 Dynamic sales columns

| Dataset | First day | Last day | Daily columns |
| --- | --- | --- | ---: |
| Evaluation | d_1 | d_1941 | 1941 |
| Validation | d_1 | d_1913 | 1913 |

### 4.4 Expected validation rules

- Daily sales must be non-negative integers.
- Daily sales columns must form an uninterrupted sequence.
- Product-store combinations must be unique within each file.
- Identifier columns must contain non-empty values.
- Each store must map to a consistent state.
- Each product must map to a consistent department and category.

### 4.5 Analytical considerations

The evaluation and validation files contain overlapping history.
They must never be appended together to create a longer history.

The evaluation file is the primary source for analytical
development.

Recorded sales represent observed transactions. Zero sales
may result from zero demand, product unavailability, store
closures or other operational factors.

## 5. Selling prices

### 5.1 Source information

- File: sell_prices.csv
- Expected primary key: (store_id, item_id, wm_yr_wk)
- Granularity: One product at one store during one retail week

### 5.2 Column definitions

| Column | Logical type | Nullable | Description |
| --- | --- | --- | --- |
| store_id | String | No | Store identifier |
| item_id | String | No | Product identifier |
| wm_yr_wk | Integer | No | Walmart retail week identifier |
| sell_price | Decimal | No | Weekly average selling price in USD |

### 5.3 Expected validation rules

- Composite price keys must be unique.
- Recorded selling prices must be positive.
- Missing price records must be investigated separately.
- Missing prices must never automatically become zero.

### 5.4 Revenue estimation

Estimated revenue is calculated using:

Estimated revenue = units sold × weekly average selling price

Individual transaction prices are unavailable. Revenue metrics
therefore represent estimates.

## 6. Submission template

### 6.1 Source information

- File: sample_submission.csv
- Expected primary key: id
- Granularity: One forecast submission series

### 6.2 Column definitions

| Column | Logical type | Nullable | Description |
| --- | --- | --- | --- |
| id | String | No | Forecast submission identifier |
| F1–F28 | Numeric | No | Forecast horizon positions |

The submission template provides an output format reference.
Its placeholder values must be excluded from model training
and evaluation targets.

## 7. Dataset relationships

| Source | Target | Join key | Relationship |
| --- | --- | --- | --- |
| Daily sales | Calendar | d | Many-to-one |
| Daily sales with calendar | Selling prices | store_id, item_id, wm_yr_wk | Many-to-one |

Historical sales must first be transformed from wide format
into long format.

Expected analytical grain:

(store_id, item_id, d)

Expected number of daily sales observations before filtering:

30,490 × 1,941 = 59,181,090

## 8. Join validation requirements

Before enrichment:

- Validate calendar day uniqueness.
- Validate composite selling price key uniqueness.
- Validate sales observation uniqueness.

After enrichment:

- Preserve the original sales row count using left joins.
- Preserve total units sold.
- Validate uniqueness at the daily sales grain.
- Measure unmatched calendar records.
- Measure unmatched selling price records.
- Investigate positive sales without corresponding prices.

## 9. Data leakage prevention

- Forecasting features must respect the prediction cutoff.
- Rolling statistics must exclude unavailable future observations.
- Future selling prices require evidence of availability at
  prediction time.
- Calendar features may be used when known in advance.
- Submission placeholders must be excluded from training.
- Target-derived features must use appropriate historical lags.

## 10. Dataset limitations

The source does not directly provide:

- Inventory on hand
- Lost sales
- Supplier lead times
- Product procurement costs
- Confirmed stockout indicators
- Randomized promotional treatment assignments
- Individual transaction-level selling prices

Inventory optimization and controlled experimentation will
require explicitly documented assumptions or simulated inputs.

## 11. Source preservation

Original source files are retained in the Bronze layer.

Source files must remain unmodified. Transformations must
produce separate downstream datasets.

File-level SHA-256 checksums are recorded in the acquisition
manifest.