-- =====================================================================
-- Zippto Night Owl : 01_clean.sql   (DuckDB)
-- Raw CSV  ->  stg_orders  ->  clean_orders  (+ refunds, delivered)
-- Run with:  .venv/Scripts/python src/run_pipeline.py
-- Paths are relative to the project root.
-- =====================================================================

-- ---------- 0. Load raw files exactly as delivered (all text) ----------
CREATE OR REPLACE TABLE raw_orders AS
SELECT row_number() OVER () AS raw_row_id, *
FROM read_csv('data/raw/orders.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE stores AS
SELECT store_id, city, CAST(night_enabled AS BOOLEAN) AS night_enabled
FROM read_csv('data/raw/stores.csv', header = true);

CREATE OR REPLACE TABLE customers AS
SELECT * FROM read_csv('data/raw/customers.csv', header = true);

CREATE OR REPLACE TABLE experiment_assignment AS
SELECT customer_id, experiment_group, CAST(assigned_at AS DATE) AS assigned_at
FROM read_csv('data/raw/experiment_assignment.csv', header = true);

CREATE OR REPLACE TABLE rider_cost AS
SELECT CAST(hour AS INTEGER) AS hour, CAST(rider_cost_per_order AS DOUBLE) AS rider_cost_per_order
FROM read_csv('data/raw/cost_rider_by_hour.csv', header = true);

CREATE OR REPLACE TABLE cost_sheet AS
SELECT CAST(gross_margin_on_goods AS DOUBLE)              AS gross_margin_on_goods,
       CAST(packaging_cost_per_order AS DOUBLE)           AS packaging_cost_per_order,
       CAST(night_store_cost_per_store_per_night_inr AS DOUBLE) AS night_store_cost
FROM read_json_auto('data/raw/cost_sheet.json');

-- ---------- 1. Staging: typed, IST timestamps, canonical city ----------
-- Issue: legacy_pos rows are ISO-8601 UTC ('...T..Z'); app rows are naive IST.
-- Fix  : UTC + 5h30 -> IST. (A midnight-4AM window is meaningless without this:
--        unfixed, 3,483 delivered raw rows (excluding test orders) look like "night" orders before launch.)
-- Issue: 13 spellings of 4 cities. Fix: map lower(trim(city)) to canonical name.
CREATE OR REPLACE TABLE stg_orders AS
SELECT
    raw_row_id,
    order_id,
    replace(order_id, '-R', '')                       AS base_order_id,
    customer_id, store_id, rider_id,
    city                                              AS city_raw,
    CASE lower(trim(city))
        WHEN 'mumbai'    THEN 'Mumbai'    WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'gurugram'  THEN 'Gurugram'  WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd'       THEN 'Hyderabad'
        ELSE NULL END                                 AS city,
    created_at                                        AS created_at_raw,
    (created_at LIKE '%T%Z')                          AS is_utc,
    CASE WHEN created_at LIKE '%T%Z'
         THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
         ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS created_at_ist,
    source_system,
    status,
    CAST(gmv AS DOUBLE)                               AS gmv,
    CAST(discount AS DOUBLE)                          AS discount,
    CAST(delivery_fee AS DOUBLE)                      AS delivery_fee,
    promo_code,
    CAST(promised_minutes AS INTEGER)                 AS promised_minutes,
    TRY_CAST(delivered_minutes AS DOUBLE)             AS delivered_minutes,
    (lower(is_test) = 'true' OR customer_id LIKE '%TEST%' OR order_id LIKE 'T%') AS is_test
FROM raw_orders;

-- ---------- 2. De-duplication ----------
-- Issue: 3,702 duplicate rows. 1,133 are byte-identical copies; 2,569 are the same
--        order logged by both systems (one UTC, one IST; city spelled differently).
--        After step 1 every pair agrees on order_id + IST timestamp + status + gmv.
-- Fix  : keep one row per order_id (refund ids '-R' are distinct ids), preferring
--        the app (IST-native) row, then the earliest raw row.
CREATE OR REPLACE TABLE dedup_orders AS
SELECT * EXCLUDE (rn) FROM (
    SELECT *, row_number() OVER (
        PARTITION BY order_id
        ORDER BY (source_system = 'app') DESC, raw_row_id) AS rn
    FROM stg_orders)
WHERE rn = 1;

-- ---------- 3. Remove test orders ----------
-- Issue: 917 raw rows are QA tests (is_test=True, customer C_TEST_QA, id 'T...', GMV Rs 1).
CREATE OR REPLACE TABLE clean_orders AS
SELECT * FROM dedup_orders WHERE NOT is_test;

-- ---------- 4. Refunds: separate negative rows linked to the original order ----------
-- Issue: refunds are rows with status REFUNDED, negative gmv, id '<order_id>-R',
--        stamped ~6h after the order. They are NOT orders.
-- Fix  : take them out of the order table, attach to the original order by order_id,
--        and attribute each refund to the ORIGINAL order's date / hour / city.
CREATE OR REPLACE TABLE refunds AS
SELECT base_order_id AS order_id,
       -gmv          AS refund_amount,
       created_at_ist AS refunded_at_ist
FROM clean_orders
WHERE status = 'REFUNDED';

-- ---------- 5. Delivered orders = the analysis base ----------
-- Cancelled orders (status CANCELLED) are dropped. Refunded orders stay delivered
-- (they were delivered, then partly refunded).
CREATE OR REPLACE TABLE delivered AS
SELECT o.*
FROM clean_orders o
WHERE o.status = 'DELIVERED';
