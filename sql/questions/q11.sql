-- Q11. Raw rows with timestamps stamped in UTC (ISO 'YYYY-MM-DDTHH:MM:SSZ', legacy_pos)
SELECT count(*) FILTER (WHERE created_at LIKE '%T%Z') AS utc_rows,
       count(*)                                       AS raw_rows
FROM raw_orders;
