"""Zippto Night Owl dashboard (Streamlit).

Run locally:   .venv\\Scripts\\streamlit run streamlit_app.py
Deploy:        Streamlit Community Cloud -> this repo, main branch, file streamlit_app.py
Data:          dashboard/public/data/orders.dat (all 316,981 cleaned, delivered orders), the same file
               the React dashboard uses, exported by src/export_dashboard_data.py.
"""
import sys
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).parent / "streamlit_dashboard"))
from metrics import (HOUR_BANDS, LAUNCH_WEEK, apply_filters, by, experiment, load_orders,  # noqa: E402
                     summary, waterfall)
import ui  # noqa: E402

REACT_URL = "https://kanalpawadi.github.io/zippto-night-owl-analysis/"
NIGHT, DAY, CONTROL, FREE = "#257de0", "#f47230", "#00b894", "#f2a600"
POS, NEG, INK, GRID = "#257de0", "#ec4647", "#191919", "#e7e7e7"

st.set_page_config(page_title="Zippto Night Owl dashboard", page_icon="🦉", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(ui.CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ data
@st.cache_data(show_spinner="Loading 316,981 cleaned orders…")
def get_data():
    return load_orders()


df, meta = get_data()
CITIES = meta["cities"]
GROUPS = ["Control (₹25 fee)", "Free delivery (₹0)"]


def rs(x):
    return "–" if pd.isna(x) else f"{'−' if x < 0 else ''}₹{abs(x):,.2f}"


def rs_compact(x):
    a, s = abs(x), "−" if x < 0 else ""
    if a >= 1e7:
        return f"{s}₹{a / 1e7:.2f} Cr"
    if a >= 1e5:
        return f"{s}₹{a / 1e5:.2f} L"
    return f"{s}₹{a:,.0f}"


def signed_pct(x):
    v = round(100 * x)
    return f"{v:+d}%" if v else "0%"


def pct(x, d=1):
    return "–" if pd.isna(x) else f"{100 * x:.{d}f}%"


# ------------------------------------------------------------------ filter state + drill-down
DEFAULTS = dict(weeks=(LAUNCH_WEEK, 16), cities=[], bands=[], group="All users", hour="All hours")
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("chart_gen", 0)

# Chart clicks queue a drill-down; it is applied here, before the widgets are drawn.
if "pending" in st.session_state:
    for k, v in st.session_state.pop("pending").items():
        st.session_state[k] = v
    st.session_state.chart_gen += 1  # new chart keys clear the old click selection


def drill(**kw):
    st.session_state.pending = kw
    st.rerun()


def reset():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state.chart_gen += 1


with st.sidebar:
    st.markdown('<div class="side-title">🦉 Filters</div><div class="side-sub">Every number on the page follows these '
                'filters. Click bars or table rows to drill down.</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    if c1.button("Wk 9–16", use_container_width=True, help="Since launch"):
        st.session_state.weeks = (LAUNCH_WEEK, 16)
    if c2.button("Wk 1–8", use_container_width=True, help="Before launch"):
        st.session_state.weeks = (1, LAUNCH_WEEK - 1)
    if c3.button("All 16", use_container_width=True):
        st.session_state.weeks = (1, 16)
    st.slider("Weeks (week 9 = night launch, 28 Sep)", 1, 16, key="weeks")
    st.multiselect("City", CITIES, key="cities", placeholder="All cities")
    st.multiselect("Hour band (IST)", HOUR_BANDS, key="bands", placeholder="All hours")
    st.selectbox("Hour (drill-down)", ["All hours"] + list(range(24)), key="hour",
                 format_func=lambda h: h if h == "All hours" else f"{h:02d}:00–{h + 1:02d}:00")
    st.selectbox("Experiment group", ["All users"] + GROUPS, key="group")
    st.button("Reset all filters", on_click=reset, use_container_width=True)
    st.divider()
    st.markdown(f"**Full interactive version** (React, with a what-if planner): [open it]({REACT_URL})")

f = st.session_state
sel = apply_filters(df, f.weeks, tuple(f.cities), tuple(f.bands),
                    None if f.group == "All users" else f.group,
                    None if f.hour == "All hours" else int(f.hour))
gen = f.chart_gen

# ------------------------------------------------------------------ header + KPIs
launch = apply_filters(df, (LAUNCH_WEEK, 16))
ln, ld = launch[launch.is_night], launch[~launch.is_night]
n_store_nights = meta["store_nights"]
before = (ln.cm + ln.store_cost).mean()
st.markdown(ui.hero(ln.cm.mean(), ld.cm.mean(), before, len(ln) / n_store_nights, 2300 / before, len(df)),
            unsafe_allow_html=True)

chips = [f"Weeks {f.weeks[0]}–{f.weeks[1]}"] + (f.cities or ["All cities"]) + (f.bands or [])
chips += [] if f.hour == "All hours" else [f"Hour {int(f.hour):02d}:00"]
chips += [] if f.group == "All users" else [f.group]
st.markdown('<div class="crumbs">Showing:' + "".join(f"<span>{c}</span>" for c in chips) + "</div>",
            unsafe_allow_html=True)

s = summary(sel)
if not s["orders"]:
    st.warning("No orders match these filters. Widen the weeks or clear a filter.")
    st.stop()
dn = by(sel, "day_night").set_index("day_night")


def split(col, fmt):
    parts = [f"{k} {fmt(dn.loc[k, col])}" for k in ("Night", "Day") if k in dn.index]
    return " · ".join(parts)


tiles = [
    ("Delivered orders", f"{s['orders']:,}", f"Night share {pct(s['night_share'], 2)}", False),
    ("Net GMV (after refunds)", rs_compact(s["net_gmv"]), f"Refund rate {pct(s['refund_rate'], 2)}", False),
    ("AOV", rs(s["aov"]), split("aov", rs), False),
    ("Margin per order", rs(s["cm"]), split("cm", rs), s["cm"] < 0),
    ("Repeat rate (2+ orders)", pct(s["repeat"]), f"Night repeat {pct(s['night_repeat'], 2)}", False),
    ("On-time %", pct(s["on_time"]), split("on_time", pct), False),
]
st.markdown('<div class="tiles">' + "".join(
    f'<div class="tile"><div class="l">{a}</div><div class="v{" neg" if neg else ""}">{b}</div><div class="s">{c}</div></div>'
    for a, b, c, neg in tiles) + "</div>", unsafe_allow_html=True)
card = lambda d: None if not len(d) else dict(cm=d.cm.mean(), orders=len(d), aov=d.gmv.mean(), on_time=d.on_time.mean())
st.markdown(ui.story(card(sel[sel.is_night]), card(sel[~sel.is_night])), unsafe_allow_html=True)
st.caption("On-time = delivered within the promise: 15 minutes at night, 10 in the day. Night orders are slower "
           "(12.5 vs 9.1 minutes on average) but have the looser promise.")

tabs = st.tabs(["📈 Trends", "💰 Where the money goes", "🧪 Free-delivery test", "🔎 Drill-down table",
                "✅ 12 answers", "🖥️ Full interactive version"])
color_dn = alt.Color("day_night:N", scale=alt.Scale(domain=["Night", "Day"], range=[NIGHT, DAY]),
                     legend=alt.Legend(title=None, orient="top"))

# ------------------------------------------------------------------ trends
with tabs[0], st.container(border=True):
    metric = st.selectbox("Measure", ["Margin per order", "Orders", "Net GMV", "AOV", "On-time %"], key="trend_metric")
    col = {"Margin per order": "cm", "Orders": "orders", "Net GMV": "net_gmv", "AOV": "aov", "On-time %": "on_time"}[metric]
    wk = by(sel, ["week", "day_night"])
    fmt = ".0%" if col == "on_time" else ",.0f"
    sel_week = alt.selection_point(name="wk", fields=["week"], on="click")
    base = alt.Chart(wk).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0, labelExpr="'W' + datum.value")),
        y=alt.Y(f"{col}:Q", title=metric, axis=alt.Axis(format=fmt, gridColor=GRID)),
        color=color_dn,
        tooltip=[alt.Tooltip("week:O", title="Week"), alt.Tooltip("day_night:N", title=""),
                 alt.Tooltip(f"{col}:Q", title=metric, format=".2%" if col == "on_time" else ",.2f"),
                 alt.Tooltip("orders:Q", title="Orders", format=",")])
    layers = [base.mark_line(strokeWidth=2), base.mark_point(size=60, filled=True).add_params(sel_week)]
    if f.weeks[0] <= LAUNCH_WEEK <= f.weeks[1]:
        layers.append(alt.Chart(pd.DataFrame({"week": [LAUNCH_WEEK], "t": ["Night launch"]})).mark_rule(
            strokeDash=[6, 4], color="#666666", strokeWidth=1.5).encode(x="week:O"))
    if col == "cm":
        layers.append(alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#c2c2c2").encode(y="y:Q"))
    ev = st.altair_chart(alt.layer(*layers).properties(height=340), use_container_width=True,
                         on_select="rerun", key=f"trend_{gen}")
    st.caption("Click a point to drill into that week. The dashed line marks the night launch (week 9).")
    pts = ev.selection.get("wk") if ev else None
    if pts:
        w = int(pts[0]["week"])
        drill(weeks=(w, w))

# ------------------------------------------------------------------ money
with tabs[1]:
    left, right = st.columns([5, 7])
    with left, st.container(border=True):
        which = st.radio("Margin build-up for", ["Night", "Day", "All"], horizontal=True, key="wf_which")
        part = sel if which == "All" else sel[sel.day_night == which]
        if len(part):
            wf = waterfall(part)
            wf["kind"] = np.where(wf.step.str.startswith("="), "total", np.where(wf.value >= 0, "plus", "minus"))
            wf["label"] = wf.value.map(lambda v: rs(v))
            chart = alt.Chart(wf).mark_bar(cornerRadius=4, height=20).encode(
                y=alt.Y("step:N", sort=None, title=None),
                x=alt.X("start:Q", title="₹ per order", axis=alt.Axis(gridColor=GRID)), x2="end:Q",
                color=alt.Color("kind:N", scale=alt.Scale(domain=["plus", "minus", "total"], range=[POS, NEG, INK]),
                                legend=None),
                tooltip=[alt.Tooltip("step:N", title=""), alt.Tooltip("value:Q", title="₹ per order", format=",.2f")])
            text = alt.Chart(wf).mark_text(align="left", dx=6, color="#666666").encode(
                y=alt.Y("step:N", sort=None), x=alt.X("max_end:Q"), text="label:N").transform_calculate(
                max_end="max(datum.start, datum.end)")
            st.altair_chart((chart + text).properties(height=260, title=f"Average per {which.lower()} order"),
                            use_container_width=True)
            st.caption(f"{len(part):,} orders · GMV {rs(part.gmv.mean())} − discount {rs(part.discount.mean())}; "
                       "22% of the rest is kept, then costs are paid. Night store cost = ₹2,300 per night-enabled "
                       "store per night, spread over that night's orders.")
    with right, st.container(border=True):
        hr = by(sel, "hour")
        hr["day_night"] = np.where(hr.hour < 4, "Night", "Day")
        sel_hour = alt.selection_point(name="hr", fields=["hour"], on="click")
        hchart = alt.Chart(hr).mark_bar(cornerRadiusEnd=4, size=18).encode(
            x=alt.X("hour:O", title="Hour of day (IST)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("cm:Q", title="Margin per order (₹)", axis=alt.Axis(gridColor=GRID)),
            color=color_dn,
            opacity=alt.condition(sel_hour, alt.value(1), alt.value(0.35)),
            tooltip=[alt.Tooltip("hour:O", title="Hour"), alt.Tooltip("cm:Q", title="Margin / order", format=",.2f"),
                     alt.Tooltip("orders:Q", title="Orders", format=","),
                     alt.Tooltip("rider:Q", title="Rider cost", format=",.2f"),
                     alt.Tooltip("store:Q", title="Store cost / order", format=",.2f")]).add_params(sel_hour)
        ev = st.altair_chart(hchart.properties(height=300, title="Margin per order by hour"),
                             use_container_width=True, on_select="rerun", key=f"hour_{gen}")
        st.caption("Click an hour to drill into it. No orders are placed 04:00–06:00.")
        pts = ev.selection.get("hr") if ev else None
        if pts:
            drill(hour=int(pts[0]["hour"]))

    cdn = by(sel, ["city_name", "day_night"])
    sel_city = alt.selection_point(name="city", fields=["city_name"], on="click")
    cchart = alt.Chart(cdn).mark_bar(cornerRadiusEnd=4, size=22).encode(
        x=alt.X("city_name:N", title=None, sort=CITIES, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("day_night:N", sort=["Night", "Day"]),
        y=alt.Y("cm:Q", title="Margin per order (₹)", axis=alt.Axis(gridColor=GRID)),
        color=color_dn,
        tooltip=[alt.Tooltip("city_name:N", title="City"), alt.Tooltip("day_night:N", title=""),
                 alt.Tooltip("cm:Q", title="Margin / order", format=",.2f"),
                 alt.Tooltip("orders:Q", title="Orders", format=","),
                 alt.Tooltip("store:Q", title="Store cost / order", format=",.2f")]).add_params(sel_city)
    c1, c2 = st.columns([7, 5])
    with c1, st.container(border=True):
        ev = st.altair_chart(cchart.properties(height=300, title="Margin per order by city"),
                             use_container_width=True, on_select="rerun", key=f"city_{gen}")
        st.caption("Click a city to drill into it.")
        pts = ev.selection.get("city") if ev else None
        if pts:
            drill(cities=[pts[0]["city_name"]])
    with c2, st.container(border=True):
        nt = sel[sel.is_night]
        if len(nt):
            st.markdown("**Break-even volume (night)**")
            be = nt.assign(before=nt.cm + nt.store_cost).groupby("city_name", observed=True).agg(
                orders=("cm", "size"), store=("store_cost", "sum"), before=("before", "mean")).reset_index()
            be["store_nights"] = be.store / 2300
            be["now"] = be.orders / be.store_nights
            be["needed"] = 2300 / be.before
            be["gap"] = be.needed / be.now - 1
            st.dataframe(pd.DataFrame({
                "City": be.city_name, "Orders / store-night now": be.now.round(1),
                "Needed to break even": be.needed.round(1), "Volume gap": be.gap.map(lambda x: f"{100 * x:+.0f}%"),
                "Margin before store cost": be.before.map(rs)}), hide_index=True, use_container_width=True)
            st.caption("Margin before store cost is about ₹48–50 in every city, so the gap is about volume, not price.")

# ------------------------------------------------------------------ experiment
with tabs[2], st.container(border=True):
    e = experiment(df, meta, f.weeks, tuple(f.cities), tuple(f.bands))
    if "lift" not in e:
        st.info("Pick weeks from 9 onward, with night hours included, to see the experiment.")
    else:
        c, t, L = e["control"], e["free_delivery"], e["lift"]
        st.markdown("Users were randomised 50/50 on 28 Sep. **Free delivery** paid ₹0 at night and **control** paid ₹25. "
                    "Every assigned user counts, ordering or not (intention-to-treat). The experiment-group filter does not apply here.")
        # conversion: two-proportion z-test, computed for the current selection
        pt, pc = t["converted"], c["converted"]
        pool = (pt * t["assigned"] + pc * c["assigned"]) / (t["assigned"] + c["assigned"])
        z = (pt - pc) / np.sqrt(pool * (1 - pool) * (1 / t["assigned"] + 1 / c["assigned"]))
        from scipy.stats import norm
        conv_p = 2 * norm.sf(abs(z))
        exp_tiles = [
            ("Free delivery: night orders / user", f"{t['mean']:.4f}", f"{t['orders']:,} orders / {t['assigned']:,} users"),
            ("Control: night orders / user", f"{c['mean']:.4f}", f"{c['orders']:,} orders / {c['assigned']:,} users"),
            ("Lift (free vs control)", f"{100 * L['lift']:+.1f}%", f"95% CI {100 * L['lo']:+.1f}% to {100 * L['hi']:+.1f}%"),
            ("Conversion (≥1 night order)", f"{pct(pt)} vs {pct(pc)}",
             f"p = {conv_p:.2f}: {'significant' if conv_p < 0.05 else 'not significant'}"),
        ]
        st.markdown('<div class="tiles" style="grid-template-columns:repeat(4,minmax(0,1fr))">' + "".join(
            f'<div class="tile"><div class="l">{a}</div><div class="v">{b}</div><div class="s">{c_}</div></div>'
            for a, b, c_ in exp_tiles) + "</div>", unsafe_allow_html=True)
        wkly = pd.DataFrame({"week": t["weekly"].index, "Free delivery (₹0)": t["weekly"].values,
                             "Control (₹25 fee)": c["weekly"].values})
        wkly["lift"] = wkly["Free delivery (₹0)"] / wkly["Control (₹25 fee)"] - 1
        long = wkly.melt(["week", "lift"], var_name="group", value_name="per_user")
        ch = alt.Chart(long).encode(
            x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0, labelExpr="'W' + datum.value")),
            y=alt.Y("per_user:Q", title="Night orders per assigned user", axis=alt.Axis(format=".3f", gridColor=GRID)),
            color=alt.Color("group:N", scale=alt.Scale(domain=["Free delivery (₹0)", "Control (₹25 fee)"], range=[FREE, CONTROL]),
                            legend=alt.Legend(title=None, orient="top")),
            tooltip=[alt.Tooltip("week:O", title="Week"), alt.Tooltip("group:N", title=""),
                     alt.Tooltip("per_user:Q", title="Per user", format=".4f"), alt.Tooltip("lift:Q", title="Lift", format="+.1%")])
        st.altair_chart((ch.mark_line(strokeWidth=2) + ch.mark_point(size=60, filled=True)).properties(height=300),
                        use_container_width=True)
        p_txt = "< 0.001" if L["p"] < 0.001 else f"= {L['p']:.3f}"
        st.markdown(
            f"**Read-out:** p {p_txt}. The lift is a **novelty effect**: about "
            f"{signed_pct(wkly.lift.iloc[0])} in the first week shown and {signed_pct(wkly.lift.iloc[-1])} in the last. "
            "Waiving the ₹25 fee cuts margin before store cost per night order from about ₹62 to ₹37, so night margin per "
            "assigned user falls about 31%. Full analysis: `outputs/experiment.md`.")

# ------------------------------------------------------------------ drill-down table
with tabs[3], st.container(border=True):
    st.markdown("City → hour band for the current selection. **Select a row** to drill the whole page into it.")
    tb = by(sel, ["city_name", "band_name"])
    city_tot = by(sel, ["city_name"]).assign(band_name="All")
    tb = pd.concat([city_tot, tb]).sort_values(["city_name", "band_name"], key=lambda s: s.map(
        lambda v: -1 if v == "All" else (HOUR_BANDS.index(v) if v in HOUR_BANDS else CITIES.index(v))))
    view = pd.DataFrame({
        "City": tb.city_name.astype(str), "Hour band": tb.band_name.astype(str), "Orders": tb.orders,
        "Net GMV": tb.net_gmv.map(rs_compact), "AOV": tb.aov.map(rs), "Margin / order": tb.cm.map(rs),
        "Total margin": tb.cm_total.map(rs_compact), "On-time": tb.on_time.map(pct)}).reset_index(drop=True)
    ev = st.dataframe(view, hide_index=True, use_container_width=True, on_select="rerun",
                      selection_mode="single-row", key=f"tbl_{gen}", height=560)
    rows = ev.selection.rows if ev else []
    if rows:
        r = view.iloc[rows[0]]
        drill(cities=[r["City"]], bands=[] if r["Hour band"] == "All" else [r["Hour band"]], hour="All hours")

# ------------------------------------------------------------------ 12 answers
with tabs[4], st.container(border=True):
    st.markdown("Computed live from the same data with the brief's definitions (since launch = weeks 9–16, "
                "night = 00:00–04:00 IST). These do **not** follow the sidebar filters. Queries: `sql/questions/`.")
    sl = apply_filters(df, (LAUNCH_WEEK, 16))
    bdn = by(sl, "day_night").set_index("day_night")
    city_net = by(sl, "city_name").sort_values("net_gmv", ascending=False)
    nc = by(sl[sl.is_night], "city_name").sort_values("cm")
    ex = experiment(df, meta)
    ref = sl.groupby("day_night").refund.sum() / sl.groupby("day_night").gmv.sum()
    answers = [
        ("Delivered orders after cleaning (16 weeks)", f"{len(df):,}"),
        ("Net GMV by city since launch, ranked", "; ".join(f"{i + 1}. {r.city_name} {rs_compact(r.net_gmv)}" for i, r in enumerate(city_net.itertuples()))),
        ("Share of orders since launch that are night", pct(sl.is_night.mean(), 2)),
        ("AOV night / day", f"{rs(bdn.loc['Night', 'aov'])} / {rs(bdn.loc['Day', 'aov'])}"),
        ("On-time % night / day", f"{pct(bdn.loc['Night', 'on_time'], 2)} / {pct(bdn.loc['Day', 'on_time'], 2)}"),
        ("Contribution margin per order night / day", f"{rs(bdn.loc['Night', 'cm'])} / {rs(bdn.loc['Day', 'cm'])}"),
        ("City with most negative CM per night order", f"{nc.iloc[0].city_name} ({rs(nc.iloc[0].cm)})"),
        ("Night repeat rate", pct(summary(sl)["night_repeat"], 2)),
        ("Refund rate night / day", f"{pct(ref['Night'], 2)} / {pct(ref['Day'], 2)}"),
        ("Duplicate order rows removed", "3,702 (from the cleaning log, outputs/data_quality.md)"),
        ("Raw rows with UTC timestamps", "102,224 (from the cleaning log)"),
        ("Night orders per assigned user, free vs control, lift",
         f"{ex['free_delivery']['mean']:.4f} vs {ex['control']['mean']:.4f}, {100 * ex['lift']['lift']:+.2f}%"),
    ]
    st.dataframe(pd.DataFrame([(i + 1, q, a) for i, (q, a) in enumerate(answers)], columns=["#", "Question", "Answer"]),
                 hide_index=True, use_container_width=True, height=470)

# ------------------------------------------------------------------ React version
with tabs[5]:
    st.markdown(f"The same data in a richer React interface, with a what-if profit planner: **[open in a new tab]({REACT_URL})**")
    components.iframe(REACT_URL, height=900, scrolling=True)

st.caption("Source: Zippto Night Owl dataset v1.1, cleaned by sql/01_clean.sql (duplicates, UTC timestamps, city "
           "spellings, test orders, refunds and cancellations handled). Margin per order = 22% × (GMV − discount) + "
           "delivery fee − rider cost − ₹7 packaging − night store cost. Code: github.com/kanalpawadi/zippto-night-owl-analysis")
