WITH prices AS (
    SELECT
        store_id,
        item_id,
        wm_yr_wk,
        sell_price AS raw_price,
        TRY_CAST(sell_price AS DECIMAL(18, 4)) AS price
    FROM read_csv(
        ?,
        header = true,
        all_varchar = true
    )
)

SELECT
    COUNT(*) AS total_rows,

    COUNT(DISTINCT store_id) AS unique_stores,
    COUNT(DISTINCT item_id) AS unique_products,
    COUNT(DISTINCT wm_yr_wk) AS unique_retail_weeks,

    COUNT(DISTINCT (store_id, item_id, wm_yr_wk))
        AS unique_price_keys,

    COUNT(*) - COUNT(
        DISTINCT (store_id, item_id, wm_yr_wk)
    ) AS excess_price_rows,

    COUNT(*) FILTER (
        WHERE store_id IS NULL
           OR item_id IS NULL
           OR wm_yr_wk IS NULL
    ) AS missing_key_rows,

    COUNT(*) FILTER (
        WHERE raw_price IS NULL
    ) AS missing_prices,

    COUNT(*) FILTER (
        WHERE raw_price IS NOT NULL
          AND price IS NULL
    ) AS invalid_prices,

    COUNT(*) FILTER (
        WHERE price = 0
    ) AS zero_prices,

    COUNT(*) FILTER (
        WHERE price < 0
    ) AS negative_prices,

    MIN(price) AS minimum_price,
    MAX(price) AS maximum_price,

    ROUND(AVG(price), 4) AS mean_price,
    MEDIAN(price) AS median_price,

    QUANTILE_CONT(price, 0.25) AS price_p25,
    QUANTILE_CONT(price, 0.75) AS price_p75,
    QUANTILE_CONT(price, 0.95) AS price_p95,
    QUANTILE_CONT(price, 0.99) AS price_p99

FROM prices;