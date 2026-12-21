"""Data loading and metrics for the Streamlit dashboard.

Reads the same compact order file as the React dashboard
(dashboard/public/data/orders.dat + meta.json, written by src/export_dashboard_data.py),
so both dashboards show identical numbers.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dashboard" / "public" / "data"
LAUNCH_WEEK = 9
HOUR_BANDS = ["Night 00–04", "Morning 04–10", "Midday 10–16", "Evening 16–22", "Late 22–24"]
BAND_EDGES = [0, 4, 10, 16, 22, 24]


def load_orders() -> tuple[pd.DataFrame, dict]:
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    raw = (DATA / "orders.dat").read_bytes()
    buf = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    n = meta["rows"]
    cols = {c["name"]: np.frombuffer(buf, dtype=c["type"], count=n, offset=c["offset"]) for c in meta["columns"]}
    df = pd.DataFrame({k: v.astype("float64") if v.dtype.kind == "f" else v.astype("int32") for k, v in cols.items()})
    df["city_name"] = pd.Categorical.from_codes(df.city, meta["cities"])
    df["group_name"] = pd.Categorical.from_codes(df.grp, ["Control (₹25 fee)", "Free delivery (₹0)"])
    df["is_night"] = df.hour < 4
    df["day_night"] = np.where(df.is_night, "Night", "Day")
    df["band"] = pd.cut(df.hour, BAND_EDGES, right=False, labels=range(5)).astype(int)
    df["band_name"] = pd.Categorical.from_codes(df.band, HOUR_BANDS)
    gm, pack = meta["gross_margin_on_goods"], meta["packaging_cost_per_order"]
    df["goods_margin"] = gm * (df.gmv - df.discount)
    df["net_revenue"] = df.goods_margin + df.fee
    df["rider"] = np.asarray(meta["rider_cost_by_hour"])[df.hour]
    df["packaging"] = pack
    df["cm"] = df.net_revenue - df.rider - df.packaging - df.store_cost
    df["net_gmv"] = df.gmv - df.refund
    return df, meta


def apply_filters(df: pd.DataFrame, weeks=(1, 16), cities=(), bands=(), group=None, hour=None) -> pd.DataFrame:
    m = df.week.between(*weeks)
    if cities:
        m &= df.city_name.isin(cities)
    if bands:
        m &= df.band_name.isin(bands)
    if group is not None:
        m &= df.group_name == group
    if hour is not None:
        m &= df.hour == hour
    return df[m]


def summary(d: pd.DataFrame) -> dict:
    """Headline metrics for a slice of orders."""
    n = len(d)
    if not n:
        return dict(orders=0)
    per_cust = d.groupby("cust").size()
    night = d[d.is_night]
    per_night_cust = night.groupby("cust").size()
    return dict(
        orders=n,
        night_share=night.shape[0] / n,
        gmv=d.gmv.sum(), net_gmv=d.net_gmv.sum(), refund_rate=d.refund.sum() / d.gmv.sum(),
        aov=d.gmv.mean(), cm=d.cm.mean(), cm_total=d.cm.sum(),
        on_time=d.on_time.mean(),
        repeat=(per_cust >= 2).mean(),
        night_repeat=(per_night_cust >= 2).mean() if len(per_night_cust) else np.nan,
    )


def by(d: pd.DataFrame, keys) -> pd.DataFrame:
    """Per-group metrics table."""
    g = d.groupby(keys, observed=True)
    out = g.agg(orders=("gmv", "size"), gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum"), aov=("gmv", "mean"),
                cm=("cm", "mean"), cm_total=("cm", "sum"), on_time=("on_time", "mean"),
                net_revenue=("net_revenue", "mean"), rider=("rider", "mean"), store=("store_cost", "mean"))
    return out.reset_index()


def waterfall(d: pd.DataFrame) -> pd.DataFrame:
    """Average margin build-up per order."""
    rows = [("22% goods margin", d.goods_margin.mean()), ("+ Delivery fee", d.fee.mean()),
            ("− Rider cost", -d.rider.mean()), ("− Packaging", -d.packaging.mean()),
            ("− Night store cost", -d.store_cost.mean())]
    out, run = [], 0.0
    for name, v in rows:
        out.append(dict(step=name, value=v, start=run, end=run + v))
        run += v
    out.append(dict(step="= Contribution margin", value=run, start=0.0, end=run))
    return pd.DataFrame(out)


def experiment(df: pd.DataFrame, meta: dict, weeks=(9, 16), cities=(), bands=()) -> dict:
    """Night orders per ASSIGNED user by group (intention-to-treat), with a delta-method 95% CI on the lift.
    The experiment-group filter does not apply: this compares the two groups."""
    w0, w1 = max(LAUNCH_WEEK, weeks[0]), weeks[1]
    d = apply_filters(df, (w0, w1), cities, bands)
    d = d[d.is_night]
    names = cities or meta["cities"]
    res = {}
    for g, label in enumerate(["control", "free_delivery"]):
        assigned = sum(meta["assigned_users"].get(f"{c}|{label}", 0) for c in names)
        dg = d[d.grp == g]
        per_user = dg.groupby("cust").size()
        counts = np.concatenate([per_user.values, np.zeros(max(assigned - len(per_user), 0))])
        res[label] = dict(assigned=assigned, orders=len(dg), mean=counts.mean() if assigned else np.nan,
                          var=counts.var(ddof=1) / assigned if assigned > 1 else np.nan,
                          converted=len(per_user) / assigned if assigned else np.nan,
                          weekly=dg.groupby("week").size().reindex(range(w0, w1 + 1), fill_value=0) / max(assigned, 1))
    c, t = res["control"], res["free_delivery"]
    if c["orders"] and t["orders"]:
        se = np.sqrt(t["var"] / t["mean"] ** 2 + c["var"] / c["mean"] ** 2)
        lr = np.log(t["mean"] / c["mean"])
        from scipy.stats import norm
        res["lift"] = dict(lift=np.exp(lr) - 1, lo=np.exp(lr - 1.96 * se) - 1, hi=np.exp(lr + 1.96 * se) - 1,
                           p=2 * norm.sf(abs(lr / se)))
    return res
