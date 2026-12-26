"""Zippto Night Owl - cleaning pipeline + 12 business questions.

Usage (from project root):
    .venv/Scripts/python src/run_pipeline.py

Builds data/zippto.duckdb, exports data/processed/*.parquet, and writes
outputs/answers.md and outputs/data_quality.md.
"""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
OUT = ROOT / "outputs"
PROC = ROOT / "data" / "processed"

QUESTIONS = {
    1: "How many delivered orders are there after cleaning (all 16 weeks)?",
    2: "Net GMV (GMV minus refunds) by city since launch, ranked.",
    3: "Share of orders since launch that are night orders (%).",
    4: "Average order value (GMV) of night and of day orders since launch.",
    5: "On-time % (delivered within the promised minutes) for night and day orders since launch.",
    6: "Contribution margin per order for night and day orders since launch.",
    7: "Which city has the most negative contribution margin per night order?",
    8: "Night repeat rate: of customers with a night order since launch, what % placed 2 or more?",
    9: "Refund rate (refunded GMV as % of GMV) for night and day orders since launch.",
    10: "How many duplicate order rows did you remove?",
    11: "How many raw rows have timestamps in UTC?",
    12: "Experiment: night orders per assigned user, free-delivery vs control since launch, and % lift.",
}


def inr(x):
    return f"Rs {x:,.2f}"


def short_answer(q, df):
    r = df.to_dict("records")
    by = lambda key: {row[key]: row for row in r}
    if q == 1:
        return f"**{r[0]['delivered_orders']:,}** delivered orders"
    if q == 2:
        return "; ".join(f"{x['rnk']}. {x['city']} {inr(x['net_gmv'])}" for x in r)
    if q == 3:
        return f"**{r[0]['night_share_pct']}%** ({r[0]['night_orders']:,} of {r[0]['all_orders']:,})"
    if q in (4, 5, 9):
        col = {4: "aov_gmv", 5: "on_time_pct", 9: "refund_rate_pct"}[q]
        d = by("day_night")
        fmt = inr if q == 4 else (lambda v: f"{v}%")
        return f"Night **{fmt(d['Night'][col])}**, Day **{fmt(d['Day'][col])}**"
    if q == 6:
        d = by("day_night")
        return (f"Night **{inr(d['Night']['contribution_margin_per_order'])}**, "
                f"Day **{inr(d['Day']['contribution_margin_per_order'])}**")
    if q == 7:
        return f"**{r[0]['city']}** ({inr(r[0]['cm_per_night_order'])} per night order)"
    if q == 8:
        return f"**{r[0]['night_repeat_rate_pct']}%** ({r[0]['repeat_customers']:,} of {r[0]['night_customers']:,})"
    if q == 10:
        return f"**{r[0]['duplicate_rows_removed']:,}** rows"
    if q == 11:
        return f"**{r[0]['utc_rows']:,}** raw rows"
    if q == 12:
        d = by("experiment_group")
        t, c = d["free_delivery"], d["control"]
        return (f"Free delivery **{t['night_orders_per_user']:.4f}**, control **{c['night_orders_per_user']:.4f}**, "
                f"lift **{t['lift_vs_control_pct']}%**")


def data_quality(con):
    one = lambda s: con.sql(s).fetchone()[0]
    raw = one("SELECT count(*) FROM raw_orders")
    utc = one("SELECT count(*) FROM stg_orders WHERE is_utc")
    spell = con.sql("SELECT city_raw, city, count(*) n FROM stg_orders GROUP BY ALL ORDER BY city, n DESC").df()
    noncanon = one("SELECT count(*) FROM stg_orders WHERE city_raw NOT IN ('Mumbai','Bengaluru','Gurugram','Hyderabad')")
    unmapped = one("SELECT count(*) FROM stg_orders WHERE city IS NULL")
    store_mismatch = one("SELECT count(*) FROM stg_orders o JOIN stores s USING (store_id) WHERE o.city <> s.city")
    exact_dup = raw - one("SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE (raw_row_id) FROM raw_orders)")
    dedup = one("SELECT count(*) FROM dedup_orders")
    dup_total = raw - dedup
    pair_conflicts = one("""SELECT count(*) FROM (SELECT order_id FROM stg_orders GROUP BY 1 HAVING count(*) > 1
                             AND (count(DISTINCT created_at_ist) > 1 OR count(DISTINCT status) > 1
                                  OR count(DISTINCT gmv) > 1 OR count(DISTINCT city) > 1))""")
    test_raw = one("SELECT count(*) FROM stg_orders WHERE is_test")
    test_removed = one("SELECT count(*) FROM dedup_orders WHERE is_test")
    clean = one("SELECT count(*) FROM clean_orders")
    status = con.sql("SELECT status, count(*) n FROM clean_orders GROUP BY 1 ORDER BY 1").df()
    refunds = one("SELECT count(*) FROM refunds")
    refunds_linked = one("SELECT count(*) FROM refunds WHERE order_id IN (SELECT order_id FROM delivered)")
    delivered = one("SELECT count(*) FROM delivered")
    pre_night_naive = one("""SELECT count(*) FROM stg_orders WHERE status='DELIVERED' AND NOT is_test
        AND hour(CASE WHEN is_utc THEN strptime(created_at_raw,'%Y-%m-%dT%H:%M:%SZ') ELSE created_at_ist END) < 4
        AND created_at_ist < TIMESTAMP '2026-09-28'""")
    pre_night_fixed = one("""SELECT count(*) FROM delivered WHERE hour(created_at_ist) < 4
        AND created_at_ist < TIMESTAMP '2026-09-28'""")
    sn = con.sql("""SELECT count(*) n, count(*) FILTER (WHERE night_orders = 0) empty_n,
                    count(DISTINCT night_date) nights, count(DISTINCT store_id) stores, sum(store_cost) total_cost
                    FROM store_nights""").fetchone()
    alloc_check = one("SELECT round(sum(night_store_cost), 2) FROM f_orders")

    steps = [
        ("0. Raw load", "orders.csv as delivered", "-", "-", raw, raw),
        ("1. UTC vs IST timestamps", "legacy_pos rows are ISO UTC ('...Z'); app rows are IST. "
         f"Unfixed, {pre_night_naive:,} delivered rows (duplicates included) fall in 00-04 before launch (impossible); fixed: {pre_night_fixed}.",
         f"{utc:,}", "Converted UTC + 5:30 to IST", raw, raw),
        ("2. City spellings", f"13 spellings for 4 cities (Bombay, mumbai, BLR, Bangalore, 'bengaluru ', Gurgaon, Hyd ...). "
         f"Unmapped after fix: {unmapped}; city vs store-city mismatches: {store_mismatch}.",
         f"{noncanon:,}", "Mapped lower(trim(city)) to canonical name", raw, raw),
        ("3. Duplicate rows", f"{exact_dup:,} byte-identical copies + {dup_total - exact_dup:,} cross-system copies "
         f"(same order in UTC and IST, different city spelling). Pairs disagreeing after fixes 1-2: {pair_conflicts}.",
         f"{dup_total:,}", "Kept 1 row per order_id (prefer app row)", raw, dedup),
        ("4. Test orders", f"is_test=True, customer C_TEST_QA, id 'T...', GMV Rs 1 ({test_raw:,} raw rows incl. duplicates).",
         f"{test_removed:,}", "Removed", dedup, clean),
        ("5. Refunds as negative rows", f"status REFUNDED, negative GMV, id '<order>-R'; {refunds_linked:,}/{refunds:,} link to a delivered order.",
         f"{refunds:,}", "Moved to refunds table, netted against original order", clean, clean - refunds),
        ("6. Cancelled orders", "status CANCELLED, no delivery time.",
         f"{int(status.set_index('status').loc['CANCELLED', 'n']):,}", "Excluded (delivered-only analysis)",
         clean - refunds, delivered),
    ]
    md = ["# Data quality log (M1)", "",
          "Every planted issue, rows affected, the fix, and row counts before and after. "
          "Generated by `src/run_pipeline.py` from `sql/01_clean.sql`.", "",
          "| Step | Issue found | Rows affected | Fix | Rows before | Rows after |",
          "|---|---|---:|---|---:|---:|"]
    for s in steps:
        md.append(f"| {s[0]} | {s[1]} | {s[2]} | {s[3]} | {s[4]:,} | {s[5]:,} |")
    md += ["", f"**Final analysis base: {delivered:,} delivered orders** (all 16 weeks), plus {refunds:,} refunds linked to them.", "",
           "## City spelling map", "", spell.to_markdown(index=False), "",
           "## Night store cost base", "",
           f"- {sn[3]} night-enabled stores x {sn[2]} nights (28 Sep - 22 Nov 2026) = **{sn[0]:,} store-nights**, "
           f"of which **{sn[1]:,} had no orders**.",
           f"- Total night store cost = {sn[0]:,} x Rs 2,300 = **{inr(sn[4])}**; allocated to orders in `f_orders`: {inr(alloc_check)} "
           "(each store-night's cost over its orders, plus each store's empty-night cost over that store's night orders).",
           "", "## Cleaning decisions", "",
           "- **Order of operations:** timestamps and cities are fixed *before* de-duplication; otherwise cross-system copies "
           "do not look like duplicates (different time string, different city spelling).",
           "- **Which copy is kept:** the `app` row (native IST). Both copies agree on status, GMV and delivery time, so the choice does not change any number.",
           "- **Refund attribution:** refund rows are stamped ~6 hours after the order, so they are attributed to the *original* "
           "order's date, hour and city via `order_id`, not to their own timestamp.",
           "- **Refunded orders stay delivered:** they were delivered and then (mostly partially) refunded.",
           ]
    (OUT / "data_quality.md").write_text("\n".join(md), encoding="utf-8")
    return steps


def main():
    OUT.mkdir(exist_ok=True)
    PROC.mkdir(parents=True, exist_ok=True)
    db = ROOT / "data" / "zippto.duckdb"
    if db.exists():
        db.unlink()
    con = duckdb.connect(str(db))
    import os
    os.chdir(ROOT)  # SQL uses project-relative paths
    for f in ("01_clean.sql", "02_model.sql"):
        con.execute((SQL / f).read_text(encoding="utf-8"))

    data_quality(con)

    rows, detail = [], []
    for q in range(1, 13):
        sql = (SQL / "questions" / f"q{q:02d}.sql").read_text(encoding="utf-8").strip()
        df = con.sql(sql).df()
        ans = short_answer(q, df)
        rows.append(f"| {q} | {QUESTIONS[q]} | {ans} | [`q{q:02d}.sql`](../sql/questions/q{q:02d}.sql) |")
        detail += [f"## Q{q}. {QUESTIONS[q]}", "", f"**Answer:** {ans}", "",
                   df.to_markdown(index=False, floatfmt=",.2f"), "", "```sql", sql, "```", ""]
        print(f"Q{q}: {ans}")

    md = ["# Answer table: the 12 business questions (M3)", "",
          "Definitions: night = 00:00-04:00 IST; since launch = on/after 28 Sep 2026 00:00 IST; "
          "cleaned, delivered orders only. Generated by `src/run_pipeline.py`.", "",
          "| # | Question | Answer | Query |", "|---|---|---|---|", *rows, "", "---", "", *detail]
    (OUT / "answers.md").write_text("\n".join(md), encoding="utf-8")

    for t in ("f_orders", "store_nights", "refunds"):
        con.execute(f"COPY {t} TO '{(PROC / (t + '.parquet')).as_posix()}' (FORMAT PARQUET)")
    con.close()
    print("Wrote outputs/answers.md, outputs/data_quality.md, data/processed/*.parquet")


if __name__ == "__main__":
    main()
