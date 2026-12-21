-- =====================================================================
-- Zippto Night Owl : 03_unit_economics.sql   (DuckDB)  -- M2
-- Contribution margin build-up per order, since launch:
--   GMV -> - discount -> goods revenue -> x 22% gross margin -> + delivery fee
--   = net revenue -> - rider cost(hour) -> - Rs 7 packaging -> - night store cost = CM
-- Night store cost uses f_orders.night_store_cost, whose total equals the full
-- calendar cost of 896 store-nights x Rs 2,300 (checked in data_quality.md).
-- Each block starting with "-- name:" is run by src/unit_economics.py.
-- =====================================================================

-- name: waterfall_day_night
SELECT day_night,
       count(*)                                                    AS orders,
       round(avg(gmv), 2)                                          AS gmv,
       round(avg(discount), 2)                                     AS discount,
       round(avg(gmv - discount), 2)                               AS goods_revenue,
       round(avg(0.22 * (gmv - discount)), 2)                      AS gross_margin_22pct,
       round(avg(delivery_fee), 2)                                 AS delivery_fee,
       round(avg(net_revenue), 2)                                  AS net_revenue,
       round(avg(rider_cost), 2)                                   AS rider_cost,
       round(avg(packaging_cost), 2)                               AS packaging,
       round(avg(net_revenue - rider_cost - packaging_cost), 2)    AS cm_before_store,
       round(avg(night_store_cost), 2)                             AS night_store_cost,
       round(avg(contribution_margin), 2)                          AS cm_per_order,
       round(100 * sum(contribution_margin) / sum(gmv), 2)         AS cm_pct_of_gmv,
       round(sum(contribution_margin), 0)                          AS total_cm
FROM f_orders WHERE since_launch
GROUP BY day_night ORDER BY day_night DESC;

-- name: by_hour_band
SELECT hour_band,
       count(*)                                                 AS orders,
       round(avg(gmv), 2)                                       AS aov,
       round(avg(net_revenue), 2)                               AS net_revenue,
       round(avg(rider_cost), 2)                                AS rider_cost,
       round(avg(packaging_cost), 2)                            AS packaging,
       round(avg(night_store_cost), 2)                          AS night_store_cost,
       round(avg(contribution_margin), 2)                       AS cm_per_order,
       round(sum(contribution_margin), 0)                       AS total_cm
FROM f_orders WHERE since_launch
GROUP BY hour_band ORDER BY hour_band;

-- name: by_hour
SELECT order_hour, count(*) AS orders, round(avg(gmv), 2) AS aov,
       round(avg(net_revenue), 2) AS net_revenue, round(avg(rider_cost), 2) AS rider_cost,
       round(avg(night_store_cost), 2) AS night_store_cost,
       round(avg(contribution_margin), 2) AS cm_per_order
FROM f_orders WHERE since_launch
GROUP BY order_hour ORDER BY order_hour;

-- name: by_city_day_night
SELECT city, day_night, count(*) AS orders,
       round(avg(gmv), 2)                                       AS aov,
       round(avg(net_revenue), 2)                               AS net_revenue,
       round(avg(rider_cost + packaging_cost), 2)               AS rider_plus_packaging,
       round(avg(net_revenue - rider_cost - packaging_cost), 2) AS cm_before_store,
       round(avg(night_store_cost), 2)                          AS night_store_cost,
       round(avg(contribution_margin), 2)                       AS cm_per_order,
       round(sum(contribution_margin), 0)                       AS total_cm
FROM f_orders WHERE since_launch
GROUP BY city, day_night ORDER BY day_night DESC, cm_per_order;

-- name: night_by_experiment_group
-- Free delivery removes the Rs 25 night fee: same costs, less revenue per order.
SELECT experiment_group, count(*) AS night_orders,
       round(avg(gmv), 2) AS aov, round(avg(delivery_fee), 2) AS delivery_fee,
       round(avg(net_revenue), 2) AS net_revenue,
       round(avg(net_revenue - rider_cost - packaging_cost), 2) AS cm_before_store,
       round(avg(contribution_margin), 2) AS cm_per_order
FROM f_orders WHERE since_launch AND is_night
GROUP BY experiment_group ORDER BY experiment_group;

-- name: night_by_week
SELECT weeks_since_launch, count(*) AS night_orders,
       round(count(*) / 112.0, 1) AS orders_per_store_night,   -- 16 stores x 7 nights
       round(avg(net_revenue - rider_cost - packaging_cost), 2) AS cm_before_store,
       round(avg(night_store_cost), 2) AS night_store_cost,
       round(avg(contribution_margin), 2) AS cm_per_order,
       round(sum(contribution_margin), 0) AS total_cm
FROM f_orders WHERE since_launch AND is_night
GROUP BY 1 ORDER BY 1;

-- name: breakeven_by_city
-- Orders a store needs per night for the variable margin to cover Rs 2,300.
WITH o AS (
    SELECT coalesce(city, 'All cities') AS city, count(*) AS night_orders,
           avg(net_revenue - rider_cost - packaging_cost) AS cm_before_store
    FROM f_orders WHERE since_launch AND is_night
    GROUP BY GROUPING SETS ((city), ())
), s AS (
    SELECT coalesce(city, 'All cities') AS city, count(*) AS store_nights, sum(store_cost) AS store_cost
    FROM store_nights GROUP BY GROUPING SETS ((city), ())
)
SELECT city, night_orders, store_nights,
       round(night_orders * 1.0 / store_nights, 1)        AS orders_per_store_night,
       round(cm_before_store, 2)                          AS cm_before_store,
       round(2300 / cm_before_store, 1)                   AS breakeven_orders_per_store_night,
       round(100.0 * (2300 / cm_before_store) / (night_orders * 1.0 / store_nights) - 100, 1) AS volume_gap_pct,
       round(night_orders * cm_before_store - store_cost, 0) AS night_cm_total
FROM o JOIN s USING (city)
ORDER BY city = 'All cities', volume_gap_pct;

-- name: refund_sensitivity
-- Brief's CM ignores refunds. Sensitivity: treat the refunded amount as lost revenue.
SELECT day_night,
       round(avg(contribution_margin), 2)                   AS cm_per_order,
       round(avg(refund_amount), 2)                         AS refund_per_order,
       round(avg(contribution_margin - refund_amount), 2)   AS cm_after_full_refund
FROM f_orders WHERE since_launch
GROUP BY day_night ORDER BY day_night DESC;

-- name: pre_vs_post_day
-- Did day volume or day margin change after night launched? (cannibalisation check)
SELECT CASE WHEN since_launch THEN 'post (wk 9-16)' ELSE 'pre (wk 1-8)' END AS period,
       count(*) FILTER (WHERE NOT is_night)                      AS day_orders,
       round(avg(gmv) FILTER (WHERE NOT is_night), 2)            AS day_aov,
       round(avg(contribution_margin) FILTER (WHERE NOT is_night), 2) AS day_cm_per_order,
       count(*) FILTER (WHERE is_night)                          AS night_orders
FROM f_orders GROUP BY 1 ORDER BY 1 DESC;
