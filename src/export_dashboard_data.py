"""Export cleaned orders as a compact columnar binary for the React dashboard.

Usage (after run_pipeline.py): .venv/Scripts/python src/export_dashboard_data.py
Writes dashboard/public/data/orders.dat (gzip, decompressed in the browser)
and dashboard/public/data/meta.json (column layout, dimension labels, denominators),
plus dashboard/src/headline.json (the numbers shown while the order file is still loading).
"""
import gzip
import json
from pathlib import Path
import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "dashboard" / "public" / "data"

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
GROUPS = ["control", "free_delivery"]

# column name -> numpy dtype; floats first so every column stays 4-byte aligned
COLUMNS = [
    ("gmv", "float32"), ("discount", "float32"), ("refund", "float32"),
    ("store_cost", "float32"),
    ("cust", "uint16"),
    ("city", "uint8"), ("hour", "uint8"), ("week", "uint8"), ("grp", "uint8"),
    ("fee", "uint8"), ("on_time", "uint8"), ("promised", "uint8"), ("delivered", "uint8"),
]


def write_headline(con):
    """Headline numbers for the loading screen. Run after orders.dat is written: it records its size."""
    total = con.sql("SELECT count(*) FROM f_orders").fetchone()[0]
    night_n, night_cm, before = con.sql("""SELECT count(*), avg(contribution_margin), avg(contribution_margin + night_store_cost)
                                           FROM f_orders WHERE week_no >= 9 AND day_night = 'Night'""").fetchone()
    day_cm = con.sql("SELECT avg(contribution_margin) FROM f_orders WHERE week_no >= 9 AND day_night = 'Day'").fetchone()[0]
    nights, cost = con.sql("SELECT count(*), sum(store_cost) FROM store_nights").fetchone()
    per_night = float(cost) / nights
    headline = {
        "orders_total": total,
        "night_margin": round(float(night_cm), 4),
        "day_margin": round(float(day_cm), 4),
        "night_margin_before_store": round(float(before), 4),
        "store_cost_per_night": per_night,
        "orders_per_store_night": round(night_n / nights, 4),
        "breakeven_orders": round(per_night / float(before), 4),
        "data_bytes": (DEST / "orders.dat").stat().st_size,
    }
    (ROOT / "dashboard" / "src" / "headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")
    return headline


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(ROOT / "data" / "zippto.duckdb"), read_only=True)

    # Sanity: orders are always in the customer's home city, so customer-city
    # denominators line up with order-city filters in the experiment panel.
    mismatch = con.sql("""SELECT count(*) FROM f_orders f JOIN customers c USING (customer_id)
                          WHERE f.city <> c.city""").fetchone()[0]
    assert mismatch == 0, f"{mismatch} orders outside the customer's home city"

    df = con.sql("""SELECT f.*, dense_rank() OVER (ORDER BY customer_id) - 1 AS cust_idx
                    FROM f_orders f ORDER BY created_at_ist""").df()
    assert df.cust_idx.max() < 65535
    cols = {
        "gmv": df.gmv, "discount": df.discount, "refund": df.refund_amount,
        "store_cost": df.night_store_cost, "cust": df.cust_idx,
        "city": df.city.map(CITIES.index), "hour": df.order_hour, "week": df.week_no,
        "grp": df.experiment_group.map(GROUPS.index), "fee": df.delivery_fee,
        "on_time": df.on_time.astype(int), "promised": df.promised_minutes,
        "delivered": df.delivered_minutes,
    }
    buf, layout, offset = bytearray(), [], 0
    for name, dtype in COLUMNS:
        arr = np.asarray(cols[name]).astype(dtype)
        if dtype.startswith("uint"):
            assert (np.asarray(cols[name]) == arr).all(), name
        b = arr.tobytes()
        layout.append({"name": name, "type": dtype, "offset": offset})
        buf += b
        offset += len(b)
        pad = (-offset) % 4
        buf += b"\0" * pad
        offset += pad

    assigned = con.sql("""SELECT c.city, e.experiment_group, count(*) n
                          FROM experiment_assignment e JOIN customers c USING (customer_id)
                          GROUP BY ALL""").df()
    rider = con.sql("SELECT hour, rider_cost_per_order FROM rider_cost ORDER BY hour").df()
    cs = con.sql("SELECT * FROM cost_sheet").df().iloc[0]
    meta = {
        "rows": len(df),
        "columns": layout,
        "cities": CITIES,
        "groups": GROUPS,
        "weeks": {"first_monday": "2026-08-03", "count": 16, "launch_week": 9},
        "rider_cost_by_hour": rider.rider_cost_per_order.tolist(),
        "gross_margin_on_goods": float(cs.gross_margin_on_goods),
        "packaging_cost_per_order": float(cs.packaging_cost_per_order),
        "assigned_users": {f"{r.city}|{r.experiment_group}": int(r.n) for r in assigned.itertuples()},
        "store_nights": int(con.sql("SELECT count(*) FROM store_nights").fetchone()[0]),
        "night_store_cost_total": float(con.sql("SELECT sum(store_cost) FROM store_nights").fetchone()[0]),
    }
    (DEST / "orders.dat").write_bytes(gzip.compress(bytes(buf), 9))
    (DEST / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    write_headline(con)
    print(f"{len(df):,} rows, raw {len(buf)/1e6:.1f} MB, gzip {(DEST / 'orders.dat').stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    main()
