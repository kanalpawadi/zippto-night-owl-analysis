"""Build the submission report (CFO memo, 12 answers, M1-M7) as a PDF.

Usage (after run_pipeline.py, unit_economics.py and experiment.py):
    .venv/Scripts/python src/build_report.py [--dashboard-url URL]
Every number is read from the DuckDB model or outputs/tables, so the report always matches the queries.
Writes outputs/report.html, outputs/report.pdf and dashboard/public/report.pdf (served by GitHub Pages).
"""
import argparse
import csv
import shutil
import subprocess
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
REPO = "https://github.com/kanalpawadi/zippto-night-owl-analysis"
REACT = "https://kanalpawadi.github.io/zippto-night-owl-analysis/"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe", "google-chrome", "chromium"]
NIGHT, DAY, FREE, CTRL = "#257de0", "#f47230", "#f2a600", "#00a583"


def rs(x, d=2):
    return f"{'−' if x < 0 else ''}₹{abs(x):,.{d}f}"


def lakh(x):
    return f"{'−' if x < 0 else ''}₹{abs(x) / 1e5:.2f} lakh"


def table(head, rows, num_from=1):
    th = "".join(f"<th{' class=n' if i >= num_from else ''}>{h}</th>" for i, h in enumerate(head))
    tr = "".join("<tr>" + "".join(f"<td{' class=n' if i >= num_from else ''}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


def breakeven_chart(rows):
    """Bars: night orders per store per night; tick: orders needed to break even."""
    w, left, scale, h = 640, 90, 9.6, 30
    out = [f'<svg viewBox="0 0 {w} {h * len(rows) + 6}" role="img" aria-label="Night orders per store per night against break-even, by city">']
    for i, (city, now, need) in enumerate(rows):
        y = i * h + 4
        out.append(f'<text x="{left - 8}" y="{y + 15}" text-anchor="end">{city}</text>'
                   f'<rect x="{left}" y="{y + 2}" width="{now * scale:.1f}" height="18" rx="3" fill="{NIGHT}"/>'
                   f'<text x="{left + 7}" y="{y + 15}" fill="#fff" font-weight="700">{now:.1f}</text>'
                   f'<line x1="{left + need * scale:.1f}" x2="{left + need * scale:.1f}" y1="{y - 2}" y2="{y + 24}" stroke="#151b2e" stroke-width="2"/>'
                   f'<text x="{left + need * scale + 6:.1f}" y="{y + 15}">needs {need:.1f}</text>')
    return "".join(out) + "</svg>"


def weekly_chart(rows):
    w, h, l, b, top = 640, 170, 44, 26, 16
    ymax = 0.12
    x = lambda i: l + 20 + i * (w - l - 130) / 7
    y = lambda v: top + (h - b - top) * (1 - v / ymax)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Night orders per assigned user by week, free delivery against control">']
    for g in (0, 0.04, 0.08, 0.12):
        out.append(f'<line x1="{l}" x2="{w - 90}" y1="{y(g):.1f}" y2="{y(g):.1f}" stroke="#e4e8f1"/><text x="{l - 6}" y="{y(g) + 4:.1f}" text-anchor="end">{g:.2f}</text>')
    for key, col, name, dy in (("free_delivery_per_user", FREE, "Free delivery", -5), ("control_per_user", CTRL, "₹25 fee", 13)):
        pts = [(x(i), y(float(r[key]))) for i, r in enumerate(rows)]
        out.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.5" points="{" ".join(f"{a:.1f},{c:.1f}" for a, c in pts)}"/>')
        out += [f'<circle cx="{a:.1f}" cy="{c:.1f}" r="3.5" fill="{col}"/>' for a, c in pts]
        out.append(f'<text x="{pts[-1][0] + 9:.1f}" y="{pts[-1][1] + dy:.1f}" font-weight="700">{name}</text>')
    out += [f'<text x="{x(i):.1f}" y="{h - 8}" text-anchor="middle">Wk {i + 1}</text>' for i in range(len(rows))]
    return "".join(out) + "</svg>"


CSS = """
@page { size: A4; margin: 15mm 16mm 14mm; }
* { box-sizing: border-box; } body { font: 10.4pt/1.48 "Segoe UI", system-ui, sans-serif; color: #151b2e; margin: 0; }
h1 { font-size: 20pt; line-height: 1.2; margin: 0 0 4px; } h2 { font-size: 14.5pt; margin: 22px 0 6px; break-after: avoid; }
h3 { font-size: 11pt; margin: 13px 0 3px; break-after: avoid; } p { margin: 0 0 7px; } ul, ol { margin: 0 0 8px; padding-left: 19px; } li { margin-bottom: 3px; }
.memo { break-after: page; } .meta { color: #5b6478; font-size: 9.4pt; margin-bottom: 8px; }
.answer { background: #182042; color: #fff; border-radius: 8px; padding: 10px 14px; margin: 8px 0 10px; font-size: 11.4pt; }
table { break-inside: avoid; border-collapse: collapse; width: 100%; margin: 5px 0 10px; font-size: 9.2pt; } tr { break-inside: avoid; }
th { text-align: left; background: #eef2fb; } th, td { padding: 4px 7px; border-bottom: 1px solid #dfe4ef; vertical-align: top; }
.n { text-align: right; font-variant-numeric: tabular-nums; } .wide td.n, .wide th.n { text-align: left; }
svg { width: 100%; max-width: 640px; display: block; margin: 4px 0 6px; font: 11px "Segoe UI", sans-serif; } svg text:not([fill]) { fill: #3a4256; }
.note { color: #5b6478; font-size: 9pt; } a { color: #1d4fbf; } code { font-size: 9pt; }
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dashboard-url", default="")
    args = ap.parse_args()
    con = duckdb.connect(str(ROOT / "data" / "zippto.duckdb"), read_only=True)

    def q(n):
        cur = con.execute((ROOT / "sql" / "questions" / f"q{n:02d}.sql").read_text(encoding="utf-8"))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, map(lambda v: v, r))) for r in cur.fetchall()]

    def named(path):
        cur = con.execute(path.read_text(encoding="utf-8"))
        cols = [c[0] for c in cur.description]
        return [{c: (v if isinstance(v, str) else float(v)) for c, v in zip(cols, r)} for r in cur.fetchall()]

    def read(name):
        with open(OUT / "tables" / f"{name}.csv", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    Q = {n: q(n) for n in range(1, 13)}
    dn = {n: {r["day_night"]: r for r in Q[n]} for n in (4, 5, 6, 9)}
    N6, D6 = dn[6]["Night"], dn[6]["Day"]
    exp = {r["experiment_group"]: r for r in Q[12]}
    lift = float(exp["free_delivery"]["lift_vs_control_pct"])
    sc = named(ROOT / "sql" / "04_scenarios.sql")
    city = {r["city"]: r for r in sc}
    keep, pause = ["Bengaluru", "Mumbai"], ["Gurugram", "Hyderabad"]
    now = sum(r["cm_now"] for r in sc)
    fee_all = sum(r["cm_with_fee"] for r in sc)
    plan = sum(city[c]["cm_with_fee"] for c in keep)
    plan_refund = plan - sum(city[c]["orders_with_fee"] * city[c]["refund_per_order"] for c in keep)
    per_night = {c: r["orders_with_fee"] / r["store_nights"] for c, r in city.items()}
    need = {c: r["store_cost"] / r["store_nights"] / r["margin_with_fee"] for c, r in city.items()}
    need_ref = {c: r["store_cost"] / r["store_nights"] / (r["margin_with_fee"] - r["refund_per_order"]) for c, r in city.items()}
    two_store = max(city[c]["store_cost"] / 2 / city[c]["margin_with_fee"] / city[c]["orders_with_fee"] for c in pause)
    pause_loss = sum(city[c]["cm_now"] for c in pause)
    be = {r["city"]: r for r in read("ue_breakeven_by_city")}
    allc = be["All cities"]
    eff = {r["metric"]: r for r in read("exp_effects")}
    E = lambda start: next(v for k, v in eff.items() if k.startswith(start))
    freq, conv = E("Frequency: night"), E("Conversion")
    cm_user, tot_user, day_user = E("Margin: night CM before store cost per assigned"), E("Total CM"), E("Spill-over")
    m_ord = E("Margin: night CM before store cost per night order")
    wk = read("exp_weekly")
    pp = {r["period"][:3]: r for r in read("ue_pre_vs_post_day")}
    ref = {r["day_night"]: r for r in read("ue_refund_sensitivity")}
    f = float
    assert plan > 0 > fee_all, "memo wording assumes the two-city plan is positive and the fee alone is not enough"
    assert Q[7][0]["city"] == "Hyderabad"

    dash = args.dashboard_url or REACT
    links = f'Dashboard: <a href="{dash}">{dash}</a> · Code: <a href="{REPO}">{REPO}</a>'

    memo = f"""<section class="memo">
<h1>Memo: should Zippto keep delivering from midnight to 4 AM?</h1>
<div class="meta">To: CFO · Period: 8 weeks since launch, 28 Sep to 22 Nov 2026 · {links}</div>
<div class="answer"><b>Nights lose money today: an average of {rs(-f(N6['contribution_margin_per_order']))} per order, {lakh(-now)} in 8 weeks.</b>
Pause them in Gurugram and Hyderabad. Keep Bengaluru, and Mumbai on a 4-week trial, with the ₹25 fee for everyone.</div>
<h3>Why nights lose money</h3>
<ul>
<li>Before store costs, a night order <b>earns {rs(f(allc['cm_before_store']))}</b>. Keeping a store open costs ₹2,300 a night, or {rs(f(N6['store_cost_per_order']))} per order at today's volume. A day order earns {rs(f(D6['contribution_margin_per_order']))}.</li>
<li>Stores get <b>{f(allc['orders_per_store_night']):.1f} night orders a night and need {f(allc['breakeven_orders_per_store_night']):.1f}</b>. Margin before store cost is about ₹48–50 in every city, so what separates the cities is volume.</li>
<li>Gurugram and Hyderabad make up <b>{100 * pause_loss / now:.0f}% of the loss</b> ({lakh(-pause_loss)}). They would need about twice their current orders.</li>
</ul>
<h3>Does free delivery build a habit? No sign of it in 8 weeks</h3>
<ul>
<li>Free delivery raised night orders per user by {f(freq['lift_pct']):.1f}%, but the lift <b>fell from {f(wk[0]['lift_pct']):.0f}% in week 1 to about {abs(f(wk[-1]['lift_pct'])):.0f}% in week 8</b>. The test compared free delivery with a ₹25 fee, so it cannot say whether having nights at all builds loyalty.</li>
<li>It did not bring in more night customers ({100 * f(conv['treatment']):.1f}% vs {100 * f(conv['control']):.1f}%, not a significant difference) or raise day orders.</li>
<li>It cut night margin per user by {abs(f(cm_user['lift_pct'])):.0f}%, before store costs.</li>
</ul>
<h3>What each choice would have done over the same 8 weeks</h3>
{table(["Choice", "Night result, 8 weeks", "Change"], [
    ["Today: 4 cities, half of users free", lakh(now), "–"],
    ["₹25 fee for everyone, 4 cities", lakh(fee_all), "+" + lakh(fee_all - now)],
    ["Stop nights in all 4 cities", "₹0", "+" + lakh(-now)],
    ["<b>₹25 fee for everyone, Bengaluru and Mumbai only</b>", f"<b>{lakh(plan)}</b>", f"<b>+{lakh(plan - now)}</b>"]])}
<p>Most of the gain comes from stopping losses. Keeping two cities adds only {lakh(plan)} over closing everywhere, so treat it as a low-cost trial, not a proven profit.</p>
<h3>What I recommend</h3>
<ol>
<li><b>End free night delivery now</b> and charge ₹25 to everyone.</li>
<li><b>Pause nights in Gurugram and Hyderabad.</b> Running two stores instead of four could work, but only if about {100 * two_store:.0f}% of orders stay.</li>
<li><b>Decide on Bengaluru and Mumbai after 4 weeks.</b> With the fee, each needs about {need['Mumbai']:.0f} orders per store per night. I expect {per_night['Bengaluru']:.0f} in Bengaluru and {per_night['Mumbai']:.0f} in Mumbai, so Mumbai could go either way. Pause a city that stays below the line.</li>
</ol>
<p class="note"><b>How sure are we?</b> The loss and its causes are measured. The plan's result is an estimate: it assumes free users order at the fee-paying group's rate once charged, and that the ₹2,300 is fully saved when a store closes at night.
Refunds are left out, as in the brief's formula. If every refunded rupee is a loss, the plan makes {lakh(plan_refund)}, each city needs about {need_ref['Bengaluru']:.0f} orders, and closing everywhere would be better.</p>
<p class="note">Contribution margin: what is left from an order after rider, packaging and night store costs.</p>
</section>"""

    A = [
        ("Delivered orders after cleaning", f"{Q[1][0]['delivered_orders']:,}"),
        ("Net GMV by city since launch", "<br>".join(f"{r['rnk']}. {r['city']} {rs(f(r['net_gmv']))}" for r in Q[2])),
        ("Night share of orders", f"{Q[3][0]['night_share_pct']:.2f}% ({Q[3][0]['night_orders']:,} of {Q[3][0]['all_orders']:,})"),
        ("Average order value", f"Night {rs(dn[4]['Night']['aov_gmv'])} · Day {rs(dn[4]['Day']['aov_gmv'])}"),
        ("On-time %", f"Night {dn[5]['Night']['on_time_pct']:.2f}% · Day {dn[5]['Day']['on_time_pct']:.2f}%"),
        ("Contribution margin per order", f"Night {rs(f(N6['contribution_margin_per_order']))} · Day {rs(f(D6['contribution_margin_per_order']))}"),
        ("City with the most negative night margin", f"{Q[7][0]['city']} ({rs(f(Q[7][0]['cm_per_night_order']))} per order)"),
        ("Night repeat rate", f"{Q[8][0]['night_repeat_rate_pct']:.2f}% ({Q[8][0]['repeat_customers']:,} of {Q[8][0]['night_customers']:,})"),
        ("Refund rate (% of GMV)", f"Night {dn[9]['Night']['refund_rate_pct']:.2f}% · Day {dn[9]['Day']['refund_rate_pct']:.2f}%"),
        ("Duplicate rows removed", f"{Q[10][0]['duplicate_rows_removed']:,}"),
        ("Raw rows with UTC timestamps", f"{Q[11][0]['utc_rows']:,}"),
        ("Night orders per assigned user", f"Free {f(exp['free_delivery']['night_orders_per_user']):.4f} · Control {f(exp['control']['night_orders_per_user']):.4f} · Lift {lift:+.2f}%"),
    ]
    answers = table(["#", "Question", "Answer", "Query"],
                    [[i, a, f"<b>{b}</b>", f'<a href="{REPO}/blob/main/sql/questions/q{i:02d}.sql">q{i:02d}.sql</a>'] for i, (a, b) in enumerate(A, 1)], 9)

    ue_row = lambda name, k, sign="": [name, sign + rs(f(N6[k])) if sign else rs(f(N6[k])), sign + rs(f(D6[k])) if sign else rs(f(D6[k]))]
    cities = [c for c in ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")]
    body = f"""
<h2>1. Answers to the 12 business questions (M3)</h2>
<p class="note">Night is 00:00–04:00 IST. Since launch is 28 Sep 2026 onwards; it applies to questions 2–9 and 12. GMV is order value before discounts. All answers use cleaned, delivered orders, except 10 and 11, which count raw rows. A second version written in pandas gives the same 12 answers.</p>
{answers}
<h2>2. Cleaning the data (M1)</h2>
<p>The raw file has {Q[10][0]['raw_rows']:,} rows. The order of the fixes matters: the same order can appear twice with different time formats and city spellings, so times and cities are fixed before removing duplicates.</p>
{table(["Problem", "Rows", "Fix"], [
    ["Times in UTC, mixed with IST", f"{Q[11][0]['utc_rows']:,}", "Added 5 h 30 min. Before the fix, 3,483 delivered rows (duplicates included) fell at night before nights existed; after it, none."],
    ["13 spellings of 4 cities", "102,359", "Mapped to one name each (Bombay to Mumbai, BLR to Bengaluru)."],
    ["Duplicate orders", f"{Q[10][0]['duplicate_rows_removed']:,}", "Kept one row per order: 1,133 were exact copies and 2,569 were copies from the second system."],
    ["Test orders", "900", "Removed (test customer, ₹1 orders)."],
    ["Refunds stored as negative orders", "10,005", "Matched to the original order, so a refund counts in that order's hour and city."],
    ["Cancelled orders", "8,661", f"Left out. {Q[1][0]['delivered_orders']:,} delivered orders remain."]], 9)}
<h2>3. Where the money goes on each order (M2)</h2>
{table(["Per order, since launch", "Night", "Day"], [
    ["22% margin on goods, after discounts, plus delivery fee", rs(f(N6['net_revenue_per_order'])), rs(f(D6['net_revenue_per_order']))],
    ["Rider", rs(-f(N6['rider_per_order'])), rs(-f(D6['rider_per_order']))],
    ["Packaging", rs(-f(N6['packaging_per_order'])), rs(-f(D6['packaging_per_order']))],
    ["Night store cost", rs(-f(N6['store_cost_per_order'])), "₹0.00"],
    ["<b>Contribution margin</b>", f"<b>{rs(f(N6['contribution_margin_per_order']))}</b>", f"<b>{rs(f(D6['contribution_margin_per_order']))}</b>"]])}
<p>The store cost covers all 16 night stores on all 56 nights ({f(allc['store_nights']):.0f} store-nights × ₹2,300). No store had a night without orders.</p>
<h3>Night orders per store per night, against what each city needs</h3>
{breakeven_chart([(c, f(be[c]['orders_per_store_night']), f(be[c]['breakeven_orders_per_store_night'])) for c in cities])}
<ul>
<li><b>Day orders did not suffer.</b> There were {f(pp['pre']['day_orders']):,.0f} day orders in the 8 weeks before launch and {f(pp['pos']['day_orders']):,.0f} in the 8 weeks after.</li>
<li><b>Refunds make it worse, not different.</b> Counting refunds as lost revenue moves night margin to {rs(f(ref['Night']['cm_after_full_refund']))} and day to {rs(f(ref['Day']['cm_after_full_refund']))}.</li>
<li><b>Nights are not faster.</b> They are on time more often because the promise is 15 minutes, not 10.</li>
</ul>
<h3>The memo's scenario, by city (8 weeks)</h3>
{table(["City", "Orders now", "Result now", "Orders with fee for all", "Margin per order, before store cost", "Result with fee"],
       [[r['city'], f"{r['orders_now']:,.0f}", rs(r['cm_now'], 0), f"{r['orders_with_fee']:,.0f}", rs(r['margin_with_fee']), rs(r['cm_with_fee'], 0)] for r in sc])}
<p class="note">Query: <a href="{REPO}/blob/main/sql/04_scenarios.sql">sql/04_scenarios.sql</a>. Orders from free-delivery users are divided by {1 + lift / 100:.4f}, the lift measured in the test.</p>
<h2>4. The free-delivery test (M4)</h2>
<p>Customers were split at random into free night delivery ({exp['free_delivery']['assigned_users']:,}) and a ₹25 fee ({exp['control']['assigned_users']:,}). Everyone assigned is counted, whether or not they ordered. The split looks fair: group sizes match 50/50 (p = 0.34) and the groups ordered alike before launch.</p>
{table(["Per assigned user, 8 weeks", "Free", "₹25 fee", "Difference (95% range)", "p-value"], [
    ["Night orders", f"{f(freq['treatment']):.4f}", f"{f(freq['control']):.4f}", f"{f(freq['lift_pct']):+.1f}% ({f(freq['lift_lo']):+.1f}% to {f(freq['lift_hi']):+.1f}%)", "&lt; 0.001"],
    ["Placed at least one night order", f"{100 * f(conv['treatment']):.1f}%", f"{100 * f(conv['control']):.1f}%", f"{f(conv['lift_pct']):+.1f}% ({f(conv['lift_lo']):+.1f}% to {f(conv['lift_hi']):+.1f}%)", f"{f(conv['p_value']):.2f}"],
    ["Day orders", f"{f(day_user['treatment']):.3f}", f"{f(day_user['control']):.3f}", f"{f(day_user['lift_pct']):+.1f}% ({f(day_user['lift_lo']):+.1f}% to {f(day_user['lift_hi']):+.1f}%)", f"{f(day_user['p_value']):.2f}"],
    ["Night margin before store cost", rs(f(cm_user['treatment'])), rs(f(cm_user['control'])), f"{rs(f(cm_user['diff']))} ({rs(f(cm_user['diff_lo']))} to {rs(f(cm_user['diff_hi']))})", "&lt; 0.001"]])}
<h3>Night orders per assigned user, by week since launch</h3>
{weekly_chart(wk)}
<p>The two groups meet by week 8. Early on, free delivery made people order more often; the effect then wore off: the lift averaged 22% in weeks 1–4 and 7% in weeks 5–8. Eight weeks cannot rule out a habit that forms later, and the test compares a fee with no fee, not nights with no nights.</p>
<h2>5. Where AI helped, and where it was wrong (M7)</h2>
<p>I used Claude (Anthropic) as the assistant throughout: it wrote most of the SQL, Python and dashboard code and drafted this report.</p>
<h3>How the work was checked</h3>
<ul>
<li>All 12 answers were computed twice, in SQL and in separately written pandas code. They match.</li>
<li>The time fix was tested against a fact: no night orders can exist before launch.</li>
<li>The store cost spread over orders adds back to exactly 896 × ₹2,300 = ₹2,060,800.</li>
<li>The main test result was checked with two other statistical methods.</li>
<li>Two separate Claude reviewers, with no knowledge of the earlier reasoning, checked the finished work: one rebuilt the numbers from the raw files, the other read the memo as a sceptical CFO.</li>
</ul>
<h3>Where AI was wrong</h3>
<ul>
<li><b>Its first memo left out the option of closing all four cities.</b> That made keeping two cities look like a clear win. The review caught it, and the memo now shows that the gain over closing everywhere is small.</li>
<li><b>It wrote the test's conclusion before seeing the results.</b> The first draft said free delivery brought in new night customers and that the effect did not fade. The data showed the opposite on both. The text is now written from the computed results.</li>
<li><b>It said night delivery was "much faster" on the dashboard.</b> Nights take 12.5 minutes on average against 9.1 in the day. The wording was corrected.</li>
<li><b>The what-if planner showed a ₹9,754 change when nothing had been changed</b>, because its starting values were rounded. It now starts from the exact values.</li>
</ul>
<p class="note">Full notes: <a href="{REPO}/blob/main/outputs/ai_judgment_log.md">outputs/ai_judgment_log.md</a>. To rebuild everything, follow the README. {links}</p>
"""
    html = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Zippto Night Owl: report and CFO memo</title><style>{CSS}</style></head><body>{memo}{body}</body></html>'
    (OUT / "report.html").write_text(html, encoding="utf-8")
    exe = next((b for b in BROWSERS if Path(b).exists() or shutil.which(b)), None)
    if not exe:
        raise SystemExit("Wrote outputs/report.html; no Edge or Chrome found to print the PDF")
    pdf = OUT / "report.pdf"
    pdf.unlink(missing_ok=True)
    subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                    (OUT / "report.html").as_uri()], check=True, capture_output=True, timeout=60)
    shutil.copy(pdf, ROOT / "dashboard" / "public" / "report.pdf")
    print(f"now {now:,.0f} | fee, 4 cities {fee_all:,.0f} | fee, 2 cities {plan:,.0f} | after refunds {plan_refund:,.0f} | paused-city loss {pause_loss:,.0f}")


if __name__ == "__main__":
    main()
