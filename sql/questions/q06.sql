-- Q6. Contribution margin per order, night vs day, since launch.
-- CM = 22% x (GMV - discount) + delivery fee - rider cost(hour) - Rs 7 packaging
--      - night store cost. Night store cost is the FULL calendar cost:
--      every night-enabled store x every night since launch x Rs 2,300,
--      including store-nights with no orders (taken from store_nights, not orders).
WITH o AS (
    SELECT day_night, count(*) AS orders,
           sum(net_revenue) AS net_revenue, sum(rider_cost) AS rider_cost,
           sum(packaging_cost) AS packaging_cost
    FROM f_orders WHERE since_launch GROUP BY day_night
), s AS (
    SELECT 'Night' AS day_night, sum(store_cost) AS store_cost FROM store_nights
)
SELECT o.day_night, o.orders,
       round(o.net_revenue / o.orders, 2)                 AS net_revenue_per_order,
       round(o.rider_cost / o.orders, 2)                  AS rider_per_order,
       round(o.packaging_cost / o.orders, 2)              AS packaging_per_order,
       round(coalesce(s.store_cost, 0) / o.orders, 2)     AS store_cost_per_order,
       round((o.net_revenue - o.rider_cost - o.packaging_cost - coalesce(s.store_cost, 0)) / o.orders, 2)
                                                          AS contribution_margin_per_order
FROM o LEFT JOIN s USING (day_night)
ORDER BY o.day_night DESC;
