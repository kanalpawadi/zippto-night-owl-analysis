-- Q8. Night repeat rate: of customers with >= 1 night order since launch,
--     % who placed >= 2 night orders since launch
WITH c AS (
    SELECT customer_id, count(*) AS night_orders
    FROM f_orders WHERE since_launch AND is_night GROUP BY customer_id
)
SELECT count(*)                                   AS night_customers,
       count(*) FILTER (WHERE night_orders >= 2)  AS repeat_customers,
       round(100.0 * count(*) FILTER (WHERE night_orders >= 2) / count(*), 2) AS night_repeat_rate_pct
FROM c;
