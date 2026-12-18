WITH wide AS (
    SELECT
        store_id,
        item_id,
        COLUMNS('^d_[0-9]+$')
    FROM read_csv(
        ?,
        header = true,
        all_varchar = true
    )
),

daily AS (
    SELECT
        store_id,
        item_id,
        d,

        CASE
            WHEN regexp_full_match(raw_units, '[0-9]+')
            THEN TRY_CAST(raw_units AS INTEGER)
        END AS units

    FROM wide

    UNPIVOT INCLUDE NULLS (
        raw_units FOR d IN (
            COLUMNS('^d_[0-9]+$')
        )
    )
),

cal AS (
    SELECT
        d,
        wm_yr_wk
    FROM read_csv(
        ?,
        header = true,
        all_varchar = true
    )
),

prices AS (
    SELECT
        store_id,
        item_id,
        wm_yr_wk,
        TRY_CAST(
            sell_price AS DECIMAL(12, 4)
        ) AS price
    FROM read_csv(
        ?,
        header = true,
        all_varchar = true
    )
),

series AS (
    SELECT
        store_id,
        item_id,

        COUNT(*) AS n,

        COUNT(units) AS valid_n,

        COUNTIF(units = 0) AS zeros,

        COUNTIF(wm_yr_wk IS NULL) AS no_week,

        COUNTIF(price IS NULL) AS no_price,

        COUNTIF(
            units > 0
            AND (
                price IS NULL
                OR price <= 0
            )
        ) AS unpriced_days,

        SUM(units) AS sold,

        SUM(units) FILTER (
            WHERE price > 0
        ) AS priced,

        SUM(units * price) FILTER (
            WHERE price > 0
        ) AS revenue

    FROM daily

    LEFT JOIN cal
        USING (d)

    LEFT JOIN prices
        USING (store_id, item_id, wm_yr_wk)

    GROUP BY
        store_id,
        item_id
)

SELECT
    SUM(n) AS observations,

    SUM(n - valid_n) AS invalid_cells,

    SUM(zeros) AS zero_days,

    ROUND(
        100.0 * SUM(zeros)
        / NULLIF(SUM(valid_n), 0),
        2
    ) AS zero_pct,

    COUNTIF(
        valid_n > 0
        AND zeros >= 0.8 * valid_n
    ) AS high_zero_series,

    SUM(no_week) AS missing_week_days,

    SUM(no_price) AS missing_price_days,

    SUM(unpriced_days) AS unpriced_positive_days,

    SUM(sold) AS total_units,

    COALESCE(SUM(priced), 0) AS priced_units,

    SUM(revenue) AS estimated_priced_revenue,

    ROUND(
        SUM(revenue)
        / NULLIF(SUM(priced), 0),
        4
    ) AS estimated_asp

FROM series;