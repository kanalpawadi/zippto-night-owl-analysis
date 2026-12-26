-- CFO memo scenarios: 8 weeks of night orders under three choices, by city.
-- Assumptions (all from the data):
--   * Charging the free-delivery group Rs 25 brings its orders down to the control group's rate:
--     free orders / (1 + Q12 lift). Every order then earns the control group's margin.
--   * Night store cost is avoided when a city's nights are paused; paused night orders are lost.
--   * Not modelled: users moving to day orders, one-off closing costs.
WITH lift AS (
    SELECT (count(f.order_id) FILTER (WHERE e.experiment_group = 'free_delivery') * 1.0
              / count(DISTINCT e.customer_id) FILTER (WHERE e.experiment_group = 'free_delivery'))
         / (count(f.order_id) FILTER (WHERE e.experiment_group = 'control') * 1.0
              / count(DISTINCT e.customer_id) FILTER (WHERE e.experiment_group = 'control')) AS ratio
    FROM experiment_assignment e
    LEFT JOIN f_orders f ON f.customer_id = e.customer_id AND f.since_launch AND f.is_night
), o AS (
    SELECT city,
           count(*)                                                        AS orders_now,
           count(*) FILTER (WHERE experiment_group = 'control')            AS control_orders,
           count(*) FILTER (WHERE experiment_group = 'free_delivery')      AS free_orders,
           sum(net_revenue - rider_cost - packaging_cost)                  AS before_store_now,
           avg(net_revenue - rider_cost - packaging_cost)
               FILTER (WHERE experiment_group = 'control')                 AS margin_with_fee,
           avg(refund_amount) FILTER (WHERE experiment_group = 'control')  AS refund_per_order
    FROM f_orders WHERE since_launch AND is_night GROUP BY city
), s AS (
    SELECT city, sum(store_cost) AS store_cost, count(*) AS store_nights FROM store_nights GROUP BY city
)
SELECT o.city, s.store_nights, s.store_cost, o.orders_now,
       o.before_store_now - s.store_cost                                   AS cm_now,
       o.control_orders + o.free_orders / lift.ratio                       AS orders_with_fee,
       o.margin_with_fee,
       (o.control_orders + o.free_orders / lift.ratio) * o.margin_with_fee - s.store_cost AS cm_with_fee,
       o.refund_per_order
FROM o JOIN s USING (city) CROSS JOIN lift
ORDER BY cm_with_fee DESC;
