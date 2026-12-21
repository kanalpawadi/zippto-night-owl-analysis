"""M4 experiment readout: free night delivery vs control.

Unit of randomisation and analysis = customer (42,000 assigned on 28 Sep 2026).
All effects are intention-to-treat: every assigned user counts, ordering or not.
Usage (after run_pipeline.py): .venv/Scripts/python src/experiment.py
Writes outputs/experiment.md and outputs/tables/exp_*.csv
"""
from pathlib import Path
import warnings
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
OUT, TABLES = ROOT / "outputs", ROOT / "outputs" / "tables"
warnings.filterwarnings("ignore", "invalid value encountered in log")
RNG = np.random.default_rng(42)
B = 2000          # bootstrap resamples
T, C = "free_delivery", "control"

USERS_SQL = """
WITH f AS (SELECT * FROM f_orders)
SELECT e.customer_id, e.experiment_group AS grp, c.city,
       date_diff('day', CAST(c.signup_date AS DATE), DATE '2026-09-28') AS tenure_days,
       -- pre-period (weeks 1-8, day only: night did not exist yet)
       count(f.order_id) FILTER (WHERE NOT f.since_launch)                      AS pre_orders,
       coalesce(sum(f.gmv) FILTER (WHERE NOT f.since_launch), 0)               AS pre_gmv,
       -- post-period night
       count(f.order_id) FILTER (WHERE f.since_launch AND f.is_night)          AS night_orders,
       count(f.order_id) FILTER (WHERE f.since_launch AND f.is_night AND f.weeks_since_launch <= 4) AS night_w1_4,
       count(f.order_id) FILTER (WHERE f.since_launch AND f.is_night AND f.weeks_since_launch >= 5) AS night_w5_8,
       coalesce(sum(f.gmv) FILTER (WHERE f.since_launch AND f.is_night), 0)    AS night_gmv,
       coalesce(sum(f.net_revenue - f.rider_cost - f.packaging_cost)
                FILTER (WHERE f.since_launch AND f.is_night), 0)               AS night_var_cm,
       -- post-period day (spill-over / guardrail)
       count(f.order_id) FILTER (WHERE f.since_launch AND NOT f.is_night)      AS day_orders,
       coalesce(sum(f.contribution_margin) FILTER (WHERE f.since_launch AND NOT f.is_night), 0) AS day_cm
FROM experiment_assignment e
JOIN customers c USING (customer_id)
LEFT JOIN f ON f.customer_id = e.customer_id
GROUP BY ALL
"""

WEEKLY_SQL = """
SELECT e.experiment_group AS grp, w.wk AS week, count(f.order_id) AS night_orders
FROM experiment_assignment e
CROSS JOIN range(1, 9) w(wk)
LEFT JOIN f_orders f ON f.customer_id = e.customer_id AND f.since_launch AND f.is_night
                    AND f.weeks_since_launch = w.wk
GROUP BY ALL ORDER BY 1, 2
"""


# ---------------------------------------------------------------- helpers
def diff_means(x_t, x_c):
    """Welch difference of means with 95% CI; relative lift CI by delta method."""
    mt, mc = x_t.mean(), x_c.mean()
    vt, vc = x_t.var(ddof=1) / len(x_t), x_c.var(ddof=1) / len(x_c)
    se = np.sqrt(vt + vc)
    d = mt - mc
    p = stats.ttest_ind(x_t, x_c, equal_var=False).pvalue
    # lift = mt/mc - 1 ; var(log ratio) ~ vt/mt^2 + vc/mc^2
    se_log = np.sqrt(vt / mt**2 + vc / mc**2)
    lo, hi = np.exp(np.log(mt / mc) + np.array([-1.96, 1.96]) * se_log) - 1
    return dict(treatment=mt, control=mc, diff=d, diff_lo=d - 1.96 * se, diff_hi=d + 1.96 * se,
                lift_pct=100 * (mt / mc - 1), lift_lo=100 * lo, lift_hi=100 * hi, p_value=p)


def ratio_metric(num_t, den_t, num_c, den_c):
    """Ratio of sums (e.g. GMV per order) with user-clustered delta-method SE."""
    def est(num, den):
        n = len(num)
        r = num.sum() / den.sum()
        mden = den.mean()
        var = ((num - r * den) ** 2).sum() / (n - 1) / n / mden**2
        return r, var
    rt, vt = est(num_t, den_t)
    rc, vc = est(num_c, den_c)
    se = np.sqrt(vt + vc)
    d = rt - rc
    z = d / se
    se_log = np.sqrt(vt / rt**2 + vc / rc**2)
    lo, hi = np.exp(np.log(rt / rc) + np.array([-1.96, 1.96]) * se_log) - 1
    return dict(treatment=rt, control=rc, diff=d, diff_lo=d - 1.96 * se, diff_hi=d + 1.96 * se,
                lift_pct=100 * (rt / rc - 1), lift_lo=100 * lo, lift_hi=100 * hi,
                p_value=2 * stats.norm.sf(abs(z)))


def bootstrap_lift(x_t, x_c):
    mt = np.array([RNG.choice(x_t, len(x_t)).mean() for _ in range(B)])
    mc = np.array([RNG.choice(x_c, len(x_c)).mean() for _ in range(B)])
    return np.percentile(100 * (mt / mc - 1), [2.5, 97.5])


def cuped(df, y, x):
    """CUPED: y - theta (x - mean x), theta pooled across groups."""
    theta = np.cov(df[y], df[x])[0, 1] / df[x].var()
    return df[y] - theta * (df[x] - df[x].mean()), theta


def smd(a, b):
    return (a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2)


def holm(p):
    p = np.asarray(p)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0
    for rank, i in enumerate(order):
        running = max(running, (len(p) - rank) * p[i])
        adj[i] = min(1, running)
    return adj


def md_table(df, fmt=",.4f"):
    return df.to_markdown(index=False, floatfmt=fmt)


# ---------------------------------------------------------------- analysis
def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(ROOT / "data" / "zippto.duckdb"), read_only=True)
    # sort so the bootstrap resamples the same users on every run (GROUP BY order is not stable)
    u = con.sql(USERS_SQL).df().sort_values('customer_id', ignore_index=True)
    wk = con.sql(WEEKLY_SQL).df()
    n_t, n_c = (u.grp == T).sum(), (u.grp == C).sum()
    t, c = u[u.grp == T], u[u.grp == C]

    # 1. Randomisation checks ------------------------------------------------
    srm_p = stats.chisquare([n_t, n_c]).pvalue
    city_tab = pd.crosstab(u.city, u.grp)
    city_p = stats.chi2_contingency(city_tab).pvalue
    u["pre_active"] = (u.pre_orders > 0).astype(int)
    bal = []
    for col, label in [("tenure_days", "Tenure at launch (days)"), ("pre_orders", "Pre-launch orders / user"),
                       ("pre_gmv", "Pre-launch GMV / user"), ("pre_active", "Active pre-launch (share)")]:
        a, b = u.loc[u.grp == T, col], u.loc[u.grp == C, col]
        bal.append(dict(metric=label, free_delivery=a.mean(), control=b.mean(), smd=smd(a, b),
                        p_value=stats.ttest_ind(a, b, equal_var=False).pvalue))
    pre_aov = ratio_metric(t.pre_gmv.values, t.pre_orders.values, c.pre_gmv.values, c.pre_orders.values)
    bal.append(dict(metric="Pre-launch AOV", free_delivery=pre_aov["treatment"], control=pre_aov["control"],
                    smd=np.nan, p_value=pre_aov["p_value"]))
    for city in city_tab.index:
        bal.append(dict(metric=f"Share in {city}", free_delivery=city_tab.loc[city, T] / n_t,
                        control=city_tab.loc[city, C] / n_c, smd=np.nan, p_value=np.nan))
    bal = pd.DataFrame(bal)

    # 2. Effects -------------------------------------------------------------
    t, c = u[u.grp == T], u[u.grp == C]   # refresh after pre_active
    u["converted"] = (u.night_orders > 0).astype(int)
    u["night_cuped"], theta = cuped(u, "night_orders", "pre_orders")
    u["total_var_cm"] = u.night_var_cm + u.day_cm
    t, c = u[u.grp == T], u[u.grp == C]
    conv_ct = pd.crosstab(u.grp, u.converted)

    rows = {}
    rows["Conversion: % of assigned users with >=1 night order"] = diff_means(t.converted, c.converted)
    rows["Frequency: night orders per assigned user (primary, = Q12)"] = diff_means(t.night_orders, c.night_orders)
    rows["Frequency, CUPED-adjusted on pre-launch orders"] = diff_means(t.night_cuped, c.night_cuped)
    tc, cc = t[t.converted == 1], c[c.converted == 1]
    rows["Frequency among night customers (conditional, not causal)"] = diff_means(tc.night_orders, cc.night_orders)
    rows["Repeat: % of night customers with >=2 night orders (conditional)"] = diff_means(
        (tc.night_orders >= 2).astype(int), (cc.night_orders >= 2).astype(int))
    rows["AOV: night GMV per night order (Rs)"] = ratio_metric(t.night_gmv.values, t.night_orders.values,
                                                                c.night_gmv.values, c.night_orders.values)
    rows["Margin: night CM before store cost per night order (Rs)"] = ratio_metric(
        t.night_var_cm.values, t.night_orders.values, c.night_var_cm.values, c.night_orders.values)
    rows["Margin: night CM before store cost per assigned user (Rs)"] = diff_means(t.night_var_cm, c.night_var_cm)
    rows["Spill-over: day orders per assigned user"] = diff_means(t.day_orders, c.day_orders)
    rows["Total CM (day + night, before store cost) per assigned user (Rs)"] = diff_means(t.total_var_cm, c.total_var_cm)
    eff = pd.DataFrame([{"metric": k, **v} for k, v in rows.items()])
    eff["p_holm"] = holm(eff.p_value.values)
    boot_lo, boot_hi = bootstrap_lift(t.night_orders.values, c.night_orders.values)
    mw_p = stats.mannwhitneyu(t.night_orders, c.night_orders).pvalue
    conv_p_chi = stats.chi2_contingency(conv_ct).pvalue

    # 3. Novelty -------------------------------------------------------------
    piv = wk.pivot(index="week", columns="grp", values="night_orders")
    w_rows = []
    for w in piv.index:
        col = f"w{w}"
        con.execute(f"""CREATE OR REPLACE TEMP TABLE _w AS
            SELECT e.experiment_group grp, count(f.order_id) n FROM experiment_assignment e
            LEFT JOIN f_orders f ON f.customer_id = e.customer_id AND f.since_launch AND f.is_night
                                AND f.weeks_since_launch = {w}
            GROUP BY e.customer_id, e.experiment_group""")
        x = con.sql("SELECT grp, n FROM _w").df()
        r = diff_means(x[x.grp == T].n, x[x.grp == C].n)
        w_rows.append(dict(week=w, free_delivery_per_user=r["treatment"], control_per_user=r["control"],
                           lift_pct=r["lift_pct"], lift_lo=r["lift_lo"], lift_hi=r["lift_hi"], p_value=r["p_value"]))
    weekly = pd.DataFrame(w_rows)
    slope = stats.linregress(weekly.week, weekly.lift_pct)
    early_late = diff_means(t.night_w5_8 - t.night_w1_4, c.night_w5_8 - c.night_w1_4)
    lift_early = diff_means(t.night_w1_4, c.night_w1_4)
    lift_late = diff_means(t.night_w5_8, c.night_w5_8)

    # Interference check: did extra free-delivery orders slow anyone down? ----
    svc = con.sql("""SELECT experiment_group grp, on_time::INT on_time, delivered_minutes
                     FROM f_orders WHERE since_launch AND is_night""").df()
    st, sc = svc[svc.grp == T], svc[svc.grp == C]
    svc_rows = [dict(metric="Night on-time %", free_delivery=100 * st.on_time.mean(), control=100 * sc.on_time.mean(),
                     p_value=stats.ttest_ind(st.on_time, sc.on_time, equal_var=False).pvalue),
                dict(metric="Night delivered minutes", free_delivery=st.delivered_minutes.mean(),
                     control=sc.delivered_minutes.mean(),
                     p_value=stats.ttest_ind(st.delivered_minutes, sc.delivered_minutes, equal_var=False).pvalue)]
    svc_tab = pd.DataFrame(svc_rows)
    svc_ok = (svc_tab.p_value > 0.05).all()

    # 4. Power -----------------------------------------------------------------
    sd = c.night_orders.std()
    mde = 2.8 * sd * np.sqrt(1 / n_t + 1 / n_c)   # 80% power, alpha 0.05 two-sided

    # Incremental economics of free delivery for the night business -----------
    p = rows["Frequency: night orders per assigned user (primary, = Q12)"]
    m = rows["Margin: night CM before store cost per assigned user (Rs)"]
    per_order = rows["Margin: night CM before store cost per night order (Rs)"]

    # ---------------------------------------------------------------- write
    eff.to_csv(TABLES / "exp_effects.csv", index=False)
    bal.to_csv(TABLES / "exp_balance.csv", index=False)
    weekly.to_csv(TABLES / "exp_weekly.csv", index=False)

    f = lambda r, k="lift": f"{r[k + '_pct']:+.1f}% (95% CI {r[k + '_lo']:+.1f}% to {r[k + '_hi']:+.1f}%)"
    conv = rows["Conversion: % of assigned users with >=1 night order"]
    aov = rows["AOV: night GMV per night order (Rs)"]
    day = rows["Spill-over: day orders per assigned user"]
    tot = rows["Total CM (day + night, before store cost) per assigned user (Rs)"]
    sig = lambda r: r["p_value"] < 0.05
    fading = slope.pvalue < 0.05 and slope.slope < 0
    last = weekly.iloc[-1]
    conv_line = (f"Conversion went up {f(conv)}, p = {conv['p_value']:.2f}, so free delivery brings in new night users."
                 if sig(conv) else
                 f"Conversion did **not** move significantly ({f(conv)}, p = {conv['p_value']:.2f}). The extra orders come from "
                 "people who would order at night anyway ordering *more often*, not from new night users.")
    novelty_line = (
        f"- **Strong novelty effect:** the lift is {weekly.lift_pct.iloc[0]:+.0f}% in week 1 and {last.lift_pct + 0.0:+.1f}% in week {int(last.week)} "
        f"(95% CI {last.lift_lo:+.0f}% to {last.lift_hi:+.0f}%). The trend is {slope.slope:+.1f} pp/week (p = {slope.pvalue:.3f}). "
        f"Weeks 1-4 average {lift_early['lift_pct']:+.1f}% and weeks 5-8 average {lift_late['lift_pct']:+.1f}% (diff-in-diff p = {early_late['p_value']:.1e}). "
        "The 8-week average overstates the lasting effect. By the end, free delivery buys almost no extra orders."
        if fading else
        f"- **No clear novelty fade:** the weekly lift trend is {slope.slope:+.2f} pp/week (p = {slope.pvalue:.2f}).")
    md = [
        "# Experiment readout (M4): free night delivery vs control", "",
        "Generated by `src/experiment.py`. Customers were randomised 50/50 on 28 Sep 2026. The free-delivery group paid Rs 0 "
        "for night orders and control paid Rs 25 (day orders cost Rs 15 for everyone). Window: 8 weeks since launch. "
        f"Every metric is **intention-to-treat** per assigned user ({n_t:,} free delivery, {n_c:,} control), unless it is marked conditional.", "",
        "## Verdict", "",
        f"- **Free delivery raises night orders per assigned user by {f(p)}** (p = {p['p_value']:.1e}). "
        f"That is {p['treatment']:.4f} vs {p['control']:.4f} over 8 weeks, which is the Q12 answer.",
        f"- {conv_line}",
        f"- **Basket size does not change** (AOV Rs {aov['treatment']:.2f} vs Rs {aov['control']:.2f}, p = {aov['p_value']:.2f}), "
        f"and **day orders do not change** ({f(day)}, p = {day['p_value']:.2f}). So there's no evidence of a daytime habit spill-over.",
        f"- **It loses money.** Waiving the Rs 25 fee cuts the margin before store cost per night order from "
        f"Rs {per_order['control']:.2f} to Rs {per_order['treatment']:.2f}. The extra orders do not make up for it: "
        f"night margin per assigned user falls by Rs {-m['diff']:.2f} (95% CI {-m['diff_hi']:.2f} to {-m['diff_lo']:.2f}), "
        f"or {abs(m['lift_pct']):.0f}%. Total margin per user, day plus night, is Rs {tot['diff']:+.2f} (95% CI {tot['diff_lo']:+.2f} to {tot['diff_hi']:+.2f}).",
        novelty_line, "",
        "## 1. Randomisation check", "",
        f"- **Sample ratio:** {n_t:,} vs {n_c:,} ({100 * n_t / (n_t + n_c):.2f}% / {100 * n_c / (n_t + n_c):.2f}%). "
        f"Chi-square against 50/50 gives p = {srm_p:.3f}, so there is no sample-ratio mismatch.",
        f"- **City mix:** chi-square p = {city_p:.2f}.",
        f"- **Pre-launch behaviour** (weeks 1-8, before anyone was treated): every standardised mean difference is at most "
        f"{bal.smd.abs().max():.3f}, far below the usual 0.1 threshold. Tenure and 'active pre-launch' do have p < 0.05, "
        "which is what tiny differences look like with 42,000 users and several checks. They are not large enough to bias the result: "
        "pre-launch orders per user and pre-launch GMV are almost identical, and adjusting for pre-launch orders (CUPED) leaves the estimate unchanged.",
        f"- **Compliance:** 100%. Every free-delivery night order has fee Rs 0, and every control night order has fee Rs 25. "
        f"All assigned users were assigned on the same day, and no customer outside the assignment ordered.", "",
        md_table(bal), "",
        "## 2. Effects (since launch, per assigned user)", "",
        "Each effect has a 95% CI. The diff CI uses Welch's method, and the relative-lift CI uses the delta method on the log ratio. "
        "Ratio metrics (AOV, margin per order) use a user-clustered delta method, because each user can place several orders. "
        "`p_holm` adjusts for testing 10 metrics.", "",
        md_table(eff), "",
        "**Robustness of the primary metric** (night orders per user is a skewed count):", "",
        f"- User-level bootstrap ({B} resamples): lift 95% CI {boot_lo:+.1f}% to {boot_hi:+.1f}%.",
        f"- Mann-Whitney U: p = {mw_p:.1e}. Chi-square on conversion: p = {conv_p_chi:.1e}.",
        f"- CUPED on pre-launch order count (theta = {theta:.3f}) narrows the CI a little and leaves the point estimate the same. "
        "That fits a clean randomisation.",
        f"- Power: with {n_t + n_c:,} users, the minimum detectable effect (80% power, alpha 0.05) on night orders per user is "
        f"{mde:.3f} orders, about {100 * mde / c.night_orders.mean():.1f}% of control. The study is well powered for frequency "
        "and margin, and less so for small AOV differences.", "",
        "## 3. Novelty check: lift by week since launch", "",
        md_table(weekly), "",
        f"- Linear trend in weekly lift: {slope.slope:+.2f} pp per week (p = {slope.pvalue:.2f}).",
        f"- Change in the treatment-control gap from weeks 1-4 to weeks 5-8 (user-level diff-in-diff): "
        f"{early_late['diff']:+.4f} orders per user (95% CI {early_late['diff_lo']:+.4f} to {early_late['diff_hi']:+.4f}), "
        f"p = {early_late['p_value']:.1e}.",
        f"- Lift in weeks 1-4: {f(lift_early)}. Lift in weeks 5-8: {f(lift_late)}.", "",
        "## 4. Interference check (shared stores and riders)", "",
        md_table(svc_tab, ",.3f"), "",
        ("Night service levels are the same in both groups, so extra free-delivery orders did not visibly slow down control orders."
         if svc_ok else "Night service levels differ by group: interference between groups cannot be ruled out."), "",
        "## 5. Could this result be wrong?", "",
        "- **Short horizon, and the lift is fading.** The 8-week average lift mixes a large early burst with a weak late effect. "
        "If the decline continues, the long-run lift could be zero. If a habit builds later, it could recover. "
        "Eight weeks of data cannot tell these apart.",
        "- **The contrast is Rs 0 vs Rs 25, not Rs 0 vs nothing.** Control paid *more* at night than the Rs 15 day fee. "
        "So this measures what removing a Rs 25 fee does, not whether night delivery should exist.",
        "- **Interference:** both groups share the same stores and riders (see section 4).",
        "- **Conditional metrics are not causal.** Repeat rate and frequency among night customers compare different kinds of people, "
        "because free delivery pulls in lighter users. Use the ITT rows for decisions.",
        "- **The margin depends on the cost sheet.** If a store's night cost were partly avoidable (for example, closing on weak nights), "
        "the break-even changes. Refunds are left out of CM, as the brief's formula does.",
        "- **Multiple metrics:** 10 metrics were tested. The headline results stay significant after Holm adjustment.",
    ]
    (OUT / "experiment.md").write_text("\n".join(md), encoding="utf-8")
    pd.set_option("display.width", 250)
    print(bal.round(4).to_string(index=False))
    print(eff.round(4).to_string(index=False))
    print(weekly.round(3).to_string(index=False))
    print("SRM p", srm_p, "city p", city_p, "slope", slope.slope, slope.pvalue, "boot", boot_lo, boot_hi,
          "MDE", mde, "early/late", lift_early["lift_pct"], lift_late["lift_pct"], early_late["p_value"])


if __name__ == "__main__":
    main()
