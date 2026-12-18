WITH s AS (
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
),

items AS (
    SELECT item_id
    FROM s
    GROUP BY item_id
    HAVING
        COUNT(DISTINCT dept_id) > 1
        OR COUNT(DISTINCT cat_id) > 1
),

departments AS (
    SELECT dept_id
    FROM s
    GROUP BY dept_id
    HAVING COUNT(DISTINCT cat_id) > 1
),

stores AS (
    SELECT store_id
    FROM s
    GROUP BY store_id
    HAVING COUNT(DISTINCT state_id) > 1
)

SELECT
    COUNTIF(
        LEAST(
            LENGTH(TRIM(COALESCE(id, ''))),
            LENGTH(TRIM(COALESCE(item_id, ''))),
            LENGTH(TRIM(COALESCE(dept_id, ''))),
            LENGTH(TRIM(COALESCE(cat_id, ''))),
            LENGTH(TRIM(COALESCE(store_id, ''))),
            LENGTH(TRIM(COALESCE(state_id, '')))
        ) = 0
    ) AS blank_rows,

    COUNT(id) - COUNT(DISTINCT id)
        AS duplicate_ids,

    (SELECT COUNT(*) FROM items)
        AS item_conflicts,

    (SELECT COUNT(*) FROM departments)
        AS department_conflicts,

    (SELECT COUNT(*) FROM stores)
        AS store_conflicts

FROM s;