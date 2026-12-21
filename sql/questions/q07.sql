-- Q7. City with the most negative contribution margin per night order (since launch)
WITH o AS (
    SELECT city, count(*) AS night_orders,
           sum(net_revenue - rider_cost - packaging_cost) AS cm_before_store
    FROM f_orders WHERE since_launch AND is_night GROUP BY city
), s AS (
    SELECT city, sum(store_cost) AS store_cost,
           count(*) AS store_nights, count(*) FILTER (WHERE night_orders = 0) AS empty_store_nights
    FROM store_nights GROUP BY city
)
SELECT o.city, o.night_orders, s.store_nights, s.empty_store_nights,
       round(o.cm_before_store / o.night_orders, 2)                   AS cm_before_store_per_order,
       round(s.store_cost / o.night_orders, 2)                        AS store_cost_per_order,
       round((o.cm_before_store - s.store_cost) / o.night_orders, 2)  AS cm_per_night_order
FROM o JOIN s USING (city)
ORDER BY cm_per_night_order ASC;
