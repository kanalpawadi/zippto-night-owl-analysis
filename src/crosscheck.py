"""Independent pandas re-implementation of the cleaning + 12 answers.

Shares no code with the SQL pipeline; used to verify outputs/answers.md.
Usage: .venv/Scripts/python src/crosscheck.py
"""
import json
from pathlib import Path
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
LAUNCH = pd.Timestamp("2026-09-28")

o = pd.read_csv(RAW / "orders.csv", dtype=str)
print("Q11 UTC rows:", o.created_at.str.endswith("Z").sum())

ts = pd.to_datetime(o.created_at.str.replace("T", " ").str.rstrip("Z"))
o["ist"] = ts.where(~o.created_at.str.endswith("Z"), ts + pd.Timedelta(minutes=330))
o["city"] = o.city.str.strip().str.lower().map({
    "mumbai": "Mumbai", "bombay": "Mumbai", "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "blr": "Bengaluru", "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"})
assert o.city.notna().all()
for c in ["gmv", "discount", "delivery_fee", "delivered_minutes"]:
    o[c] = pd.to_numeric(o[c])
o["promised_minutes"] = o.promised_minutes.astype(int)

n0 = len(o)
o = o.drop_duplicates(subset=["order_id", "ist", "status", "gmv"])
print("Q10 duplicates removed:", n0 - len(o), "| order_id still unique:", o.order_id.is_unique)
o = o[o.is_test != "True"]

ref = o[o.status == "REFUNDED"].assign(order_id=lambda d: d.order_id.str[:-2], refund=lambda d: -d.gmv)
d = o[o.status == "DELIVERED"].copy()
d = d.merge(ref.groupby("order_id").refund.sum(), on="order_id", how="left").fillna({"refund": 0})
print("Q1 delivered:", len(d))

d["night"] = d.ist.dt.hour < 4
s = d[d.ist >= LAUNCH].copy()
print("Q2 net GMV:", (s.groupby("city").gmv.sum() - s.groupby("city").refund.sum()).sort_values(ascending=False).round(2).to_dict())
print("Q3 night share %:", round(100 * s.night.mean(), 2))
print("Q4 AOV:", s.groupby("night").gmv.mean().round(2).to_dict())
print("Q5 on-time %:", (100 * (s.delivered_minutes <= s.promised_minutes).groupby(s.night).mean()).round(2).to_dict())

cs = json.loads((RAW / "cost_sheet.json").read_text())
rider = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
s["cm_pre"] = (cs["gross_margin_on_goods"] * (s.gmv - s.discount) + s.delivery_fee
               - s.ist.dt.hour.map(rider) - cs["packaging_cost_per_order"])
stores = pd.read_csv(RAW / "stores.csv")
night_stores = stores[stores.night_enabled].groupby("city").size()
n_nights = s[s.night].ist.dt.normalize().nunique()
store_cost = night_stores * n_nights * cs["night_store_cost_per_store_per_night_inr"]
print("store-nights:", night_stores.sum() * n_nights, "nights:", n_nights)
cm_night = (s[s.night].cm_pre.sum() - store_cost.sum()) / s.night.sum()
cm_day = s[~s.night].cm_pre.mean()
print("Q6 CM/order night, day:", round(cm_night, 2), round(cm_day, 2))
sn = s[s.night]
print("Q7 CM/night order by city:", ((sn.groupby("city").cm_pre.sum() - store_cost) / sn.groupby("city").size()).round(2).sort_values().to_dict())
k = sn.groupby("customer_id").size()
print("Q8 night repeat %:", round(100 * (k >= 2).mean(), 2), "of", len(k))
print("Q9 refund rate %:", (100 * s.groupby("night").refund.sum() / s.groupby("night").gmv.sum()).round(2).to_dict())

e = pd.read_csv(RAW / "experiment_assignment.csv")
per = sn.groupby("customer_id").size().reindex(e.customer_id, fill_value=0).groupby(e.set_index("customer_id").experiment_group).mean()
print("Q12 night orders/user:", per.round(4).to_dict(), "lift %:", round(100 * (per.free_delivery / per.control - 1), 2))
