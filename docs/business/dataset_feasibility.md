# RetailPulse AI — Dataset Feasibility Assessment

## 1. Objective

Evaluate publicly available retail datasets against the business
requirements established for RetailPulse AI and select a primary
source for analytical development.

## 2. Candidate datasets

| Dataset | Granularity | Historical scale |
| --- | --- | --- |
| M5 Forecasting | Product-store-day | 30,490 series and 1,941 days |
| Rossmann Store Sales | Store-day | 1,017,209 records |
| Corporación Favorita Grocery Sales | Product-store-day | 125,497,040 records |

## 3. Evaluation criteria

Each dataset was assessed using a five-point suitability scale.
Scores represent project-specific engineering judgments.

| Criterion | Weight | M5 | Rossmann | Favorita |
| --- | ---: | ---: | ---: | ---: |
| Product-level forecasting | 25% | 5 | 1 | 5 |
| Inventory planning | 20% | 4 | 1 | 4 |
| Revenue analysis | 15% | 5 | 5 | 2 |
| Promotional analysis | 10% | 2 | 5 | 5 |
| Feature richness | 10% | 4 | 4 | 5 |
| Data engineering potential | 10% | 5 | 3 | 5 |
| Computational feasibility | 10% | 4 | 5 | 3 |

Weighted scores are calculated as the sum of each criterion's
score multiplied by its assigned weight.

## 4. Dataset recommendation

M5 Forecasting — Accuracy is recommended as the primary dataset.

The dataset supports product-store-level forecasting, selling-price
analysis, hierarchical aggregation, calendar-based feature engineering
and revenue estimation.

Its 28-day forecasting horizon aligns with the initial business
requirements.

## 5. Primary source files

| File | Purpose |
| --- | --- |
| sales_train_evaluation.csv | Historical unit sales |
| calendar.csv | Dates, events and calendar attributes |
| sell_prices.csv | Weekly product-store selling prices |

The evaluation training file contains the longer sales history.
The shorter validation training file will not be appended to it,
as the two files contain overlapping historical observations.

## 6. Expected analytical scale

The primary sales dataset contains 30,490 product-store series
with up to 1,941 historical daily observations.

The complete unpivoted sales matrix is expected to contain
59,181,090 product-store-day observations.

Actual source dimensions will be verified during acquisition.

## 7. Data availability and limitations

| Requirement | Classification | Approach |
| --- | --- | --- |
| Historical sales | Observed | M5 sales records |
| Products and stores | Observed | M5 identifiers and hierarchy |
| Selling prices | Observed | Weekly price records |
| Calendar events | Observed | Calendar dataset |
| Revenue | Estimated | Unit sales multiplied by selling price |
| Unconstrained demand | Unobserved | Assess limitations of sales proxies |
| Inventory balances | Unavailable | Explicit inventory simulation |
| Supplier lead times | Unavailable | Scenario and sensitivity analysis |
| Product costs | Unavailable | Documented assumptions if required |
| Randomized promotions | Unavailable | Controlled experimental simulation |
| Customer identities | Unavailable | Restrict customer-level conclusions |

## 8. Computational strategy

The platform will use resource-conscious processing methods.

- Develop transformations on representative subsets.
- Use PySpark for scalable data transformations.
- Persist processed datasets in Parquet format.
- Use SQL for analytical aggregation.
- Restrict Pandas operations to manageable extracts.
- Evaluate computationally expensive models on appropriate subsets.

## 9. Data integrity policy

Observed retail data, derived analytical features and simulated
business scenarios shall remain clearly distinguishable.

Unrelated retail datasets shall not be joined using artificial
product or store relationships.

Simulated business outcomes shall not be presented as actual
commercial results.

## 10. Source references

- [M5 Forecasting — Accuracy](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data)
- [Rossmann Store Sales](https://www.kaggle.com/competitions/rossmann-store-sales/data)
- [Corporación Favorita Grocery Sales Forecasting](https://www.kaggle.com/competitions/favorita-grocery-sales-forecasting/data)

## 11. Decision status

Recommended for acquisition, subject to source access,
usage conditions and successful data validation.