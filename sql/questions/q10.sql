-- Q10. Duplicate order rows removed (raw rows - rows after keeping one per order_id)
SELECT (SELECT count(*) FROM stg_orders)                                   AS raw_rows,
       (SELECT count(*) FROM dedup_orders)                                 AS rows_after_dedup,
       (SELECT count(*) FROM stg_orders) - (SELECT count(*) FROM dedup_orders) AS duplicate_rows_removed,
       (SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE (raw_row_id) FROM raw_orders)) AS rows_after_exact_dedup_only;
