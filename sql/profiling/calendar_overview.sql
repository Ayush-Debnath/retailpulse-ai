WITH calendar AS (
    SELECT
        d,
        TRY_CAST("date" AS DATE) AS calendar_date,
        wm_yr_wk,
        event_name_1,
        event_name_2,
        snap_CA,
        snap_TX,
        snap_WI
    FROM read_csv(
        ?,
        header = true,
        all_varchar = true
    )
)

SELECT
    COUNT(*) AS total_rows,

    COUNT(DISTINCT d) AS unique_day_ids,
    COUNT(DISTINCT calendar_date) AS unique_dates,
    COUNT(DISTINCT wm_yr_wk) AS unique_retail_weeks,

    MIN(calendar_date) AS earliest_date,
    MAX(calendar_date) AS latest_date,

    DATE_DIFF(
        'day',
        MIN(calendar_date),
        MAX(calendar_date)
    ) + 1 AS expected_calendar_days,

    DATE_DIFF(
        'day',
        MIN(calendar_date),
        MAX(calendar_date)
    ) + 1 - COUNT(DISTINCT calendar_date)
        AS missing_calendar_days,

    COUNT(*) FILTER (
        WHERE calendar_date IS NULL
    ) AS missing_or_invalid_dates,

    COUNT(*) FILTER (
        WHERE event_name_1 IS NOT NULL
           OR event_name_2 IS NOT NULL
    ) AS event_days,

    COUNT(*) FILTER (
        WHERE event_name_2 IS NOT NULL
    ) AS secondary_event_days,

    COUNT(*) FILTER (
        WHERE snap_CA = '1'
    ) AS snap_ca_days,

    COUNT(*) FILTER (
        WHERE snap_TX = '1'
    ) AS snap_tx_days,

    COUNT(*) FILTER (
        WHERE snap_WI = '1'
    ) AS snap_wi_days

FROM calendar;