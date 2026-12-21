-- Q9. Refund rate (refunded GMV as % of GMV), night vs day, since launch.
-- Refund is attributed to the original order's time (night/day) via order_id.
SELECT day_night,
       round(sum(gmv), 2)           AS gmv,
       round(sum(refund_amount), 2) AS refunded_gmv,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
FROM f_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;
