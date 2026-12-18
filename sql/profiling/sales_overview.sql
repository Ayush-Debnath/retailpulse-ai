WITH sales AS (
    SELECT
        id,
        item_id,
        dept_id,
        cat_id,
        store_id,
        state_id
    FROM read_csv(
        ?,
        header = true,
        all_varchar = true
    )
)

SELECT
    COUNT(*) AS total_rows,

    COUNT(DISTINCT id) AS unique_series,
    COUNT(DISTINCT item_id) AS unique_products,
    COUNT(DISTINCT dept_id) AS unique_departments,
    COUNT(DISTINCT cat_id) AS unique_categories,
    COUNT(DISTINCT store_id) AS unique_stores,
    COUNT(DISTINCT state_id) AS unique_states,

    COUNT(DISTINCT (item_id, store_id))
        AS unique_product_store_pairs,

    COUNT(*) - COUNT(DISTINCT (item_id, store_id))
        AS excess_product_store_rows,

    COUNT(*) FILTER (
        WHERE item_id IS NULL
           OR store_id IS NULL
    ) AS missing_key_rows

FROM sales;