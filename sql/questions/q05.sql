-- Q5. On-time % (delivered_minutes <= promised_minutes), night vs day, since launch
SELECT day_night, count(*) AS orders,
       round(100.0 * avg(CASE WHEN on_time THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM f_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;
