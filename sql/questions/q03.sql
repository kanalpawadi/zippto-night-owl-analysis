-- Q3. Share of delivered orders since launch that are night orders (%)
SELECT count(*) FILTER (WHERE is_night)                         AS night_orders,
       count(*)                                                 AS all_orders,
       round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS night_share_pct
FROM f_orders
WHERE since_launch;
