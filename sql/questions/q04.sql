-- Q4. Average order value (GMV) of night and of day orders since launch
SELECT day_night, count(*) AS orders, round(avg(gmv), 2) AS aov_gmv
FROM f_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;
