-- =====================================================================
-- Zippto Night Owl : 02_model.sql   (DuckDB)
-- Builds store_nights and f_orders (one row per delivered order with
-- time flags, refunds, experiment group and full unit economics).
-- =====================================================================

-- ---------- Store-nights: every night-enabled store x every night since launch ----------
-- Night store cost is a fixed Rs 2,300 per night-enabled store per night (00:00-04:00 IST)
-- since launch, whether or not the store got an order. So it is built from the
-- calendar, not from orders.
CREATE OR REPLACE TABLE store_nights AS
WITH nights AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(DATE '2026-09-28',
                         (SELECT max(CAST(created_at_ist AS DATE)) FROM delivered),
                         INTERVAL 1 DAY) t(d)
),
night_orders AS (
    SELECT store_id, CAST(created_at_ist AS DATE) AS night_date, count(*) AS orders
    FROM delivered
    WHERE hour(created_at_ist) < 4 AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY ALL
)
SELECT s.store_id, s.city, n.night_date,
       coalesce(o.orders, 0)                    AS night_orders,
       (SELECT night_store_cost FROM cost_sheet) AS store_cost
FROM stores s
CROSS JOIN nights n
LEFT JOIN night_orders o USING (store_id, night_date)
WHERE s.night_enabled;

-- Per-order allocation of night store cost:
--   (a) a store-night's cost is spread over that store-night's orders;
--   (b) cost of that store's EMPTY store-nights is spread over all of the
--       store's night orders, so no store cost is lost from the totals.
CREATE OR REPLACE TABLE store_cost_alloc AS
WITH per_store AS (
    SELECT store_id,
           sum(night_orders)                                        AS store_night_orders,
           sum(CASE WHEN night_orders = 0 THEN store_cost ELSE 0 END) AS empty_cost
    FROM store_nights GROUP BY 1
)
SELECT sn.store_id, sn.night_date,
       sn.store_cost / sn.night_orders
         + ps.empty_cost / nullif(ps.store_night_orders, 0) AS store_cost_per_order
FROM store_nights sn JOIN per_store ps USING (store_id)
WHERE sn.night_orders > 0;

-- ---------- Order fact table ----------
CREATE OR REPLACE TABLE f_orders AS
WITH r AS (
    SELECT order_id, sum(refund_amount) AS refund_amount FROM refunds GROUP BY 1
),
base AS (
    SELECT d.*,
           CAST(d.created_at_ist AS DATE)                              AS order_date,
           hour(d.created_at_ist)                                       AS order_hour,
           hour(d.created_at_ist) < 4                                   AS is_night,
           d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'          AS since_launch,
           CAST(floor(date_diff('day', DATE '2026-08-03', CAST(d.created_at_ist AS DATE)) / 7) AS INTEGER) + 1 AS week_no
    FROM delivered d
)
SELECT
    b.order_id, b.customer_id, b.store_id, b.rider_id, b.city,
    b.created_at_ist, b.order_date, b.order_hour, b.is_night, b.since_launch, b.week_no,
    CASE WHEN b.since_launch THEN b.week_no - 8 END                    AS weeks_since_launch,
    CASE
        WHEN b.order_hour < 4  THEN '1. Night 00-04'
        WHEN b.order_hour < 10 THEN '2. Morning 04-10'
        WHEN b.order_hour < 16 THEN '3. Midday 10-16'
        WHEN b.order_hour < 22 THEN '4. Evening 16-22'
        ELSE                        '5. Late 22-24' END               AS hour_band,
    CASE WHEN b.order_hour < 4 THEN 'Night' ELSE 'Day' END             AS day_night,
    b.source_system, b.promo_code,
    b.gmv, b.discount, b.delivery_fee,
    coalesce(r.refund_amount, 0)                                       AS refund_amount,
    b.gmv - coalesce(r.refund_amount, 0)                               AS net_gmv,
    b.promised_minutes, b.delivered_minutes,
    (b.delivered_minutes <= b.promised_minutes)                        AS on_time,
    e.experiment_group,
    -- unit economics (cost_sheet.json): net revenue = 22% x (GMV - discount) + delivery fee
    cs.gross_margin_on_goods * (b.gmv - b.discount) + b.delivery_fee   AS net_revenue,
    rc.rider_cost_per_order                                            AS rider_cost,
    cs.packaging_cost_per_order                                        AS packaging_cost,
    CASE WHEN b.is_night AND b.since_launch
         THEN coalesce(sa.store_cost_per_order, 0) ELSE 0 END          AS night_store_cost
FROM base b
CROSS JOIN cost_sheet cs
JOIN rider_cost rc ON rc.hour = b.order_hour
LEFT JOIN r ON r.order_id = b.order_id
LEFT JOIN experiment_assignment e ON e.customer_id = b.customer_id
LEFT JOIN store_cost_alloc sa ON sa.store_id = b.store_id AND sa.night_date = b.order_date;

ALTER TABLE f_orders ADD COLUMN contribution_margin DOUBLE;
UPDATE f_orders
SET contribution_margin = net_revenue - rider_cost - packaging_cost - night_store_cost;
