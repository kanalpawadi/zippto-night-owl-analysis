"""Custom look for the Streamlit dashboard, matching the React app (navy hero, soft cards, pill tabs)."""
import base64
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).parent / "assets"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root { --navy:#182042; --page:#f4f6fb; --card:#ffffff; --ink:#151b2e; --ink2:#5b6478; --line:rgba(21,27,46,.08);
        --accent:#2563eb; --night:#257de0; --day:#f47230; --neg:#c42b2c; --pos:#0f7a2a;
        --shadow:0 1px 2px rgba(16,24,40,.04), 0 6px 18px rgba(16,24,40,.06); }
html, body, [class*="css"], .stApp, button, input, textarea { font-family:"Plus Jakarta Sans", system-ui, "Segoe UI", sans-serif !important; }
.stApp { background:var(--page); }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display:none !important; }
[data-testid="stHeader"] { background:transparent; }
.block-container { padding-top:1.4rem; max-width:1360px; }

/* sidebar */
[data-testid="stSidebar"] { background:var(--navy); }
[data-testid="stSidebar"] * { color:#e8ecfb; }
[data-testid="stSidebar"] input { color:var(--ink) !important; -webkit-text-fill-color:var(--ink) !important; }
[data-testid="stSidebar"] [role="group"] *, [data-testid="stSidebar"] [data-baseweb="tag"] * { color:var(--ink); }
[data-testid="stSidebar"] [data-baseweb="tag"] { background:#dbe7ff !important; }
[data-testid="stSidebar"] .stButton button { font-size:12px; padding:4px 6px; min-height:34px; background:rgba(255,255,255,.08); border:1px solid rgba(255,255,255,.18); border-radius:999px; }
[data-testid="stSidebar"] .stButton button:hover { background:rgba(255,255,255,.16); border-color:rgba(255,255,255,.35); }
[data-testid="stSidebar"] a { color:#ffb37a !important; }
[data-testid="stSidebar"] [data-testid="stSliderThumbValue"], [data-testid="stSidebar"] [data-testid="stSliderTickBar"] * { color:#ffffff !important; }
.side-title { font-size:20px; font-weight:800; margin:0 0 2px; }
.side-sub { font-size:12.5px; opacity:.75; margin-bottom:10px; }

/* hero */
.hero { display:grid; grid-template-columns:1.1fr 1fr; background:var(--navy); color:#f8faff; border-radius:22px;
        overflow:hidden; box-shadow:var(--shadow); margin-bottom:16px; min-height:290px; }
.hero-text { padding:26px 30px; display:flex; flex-direction:column; justify-content:center; gap:10px; }
.hero-pill { align-self:flex-start; font-size:12.5px; padding:5px 12px; border-radius:999px; background:rgba(255,255,255,.1);
             border:1px solid rgba(255,255,255,.16); }
.hero-pill b { color:#4ade80; }
.hero h1 { font-size:31px; line-height:1.15; margin:0; font-weight:800; color:#fff; padding:0; }
.hero-answer { align-self:flex-start; font-weight:700; padding:7px 14px; border-radius:10px; background:rgba(236,70,71,.18);
               border:1px solid rgba(236,70,71,.45); color:#ffd2d2; }
.hero p { margin:0; color:#c9d1ee; font-size:14.5px; line-height:1.5; }
.hero-stats { display:flex; gap:10px; flex-wrap:wrap; margin-top:4px; }
.hero-stat { background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.12); border-radius:12px; padding:8px 12px; }
.hero-stat span { display:block; font-size:11.5px; color:#aab4d8; }
.hero-stat b { font-size:18px; color:#fff; }
.hero-img { background-size:cover; background-position:center; min-height:260px; position:relative; }
.hero-img::before { content:""; position:absolute; inset:0; background:linear-gradient(90deg, var(--navy) 0%, rgba(24,32,66,0) 35%); }
@media (max-width: 900px) { .hero { grid-template-columns:1fr; } .hero-img { min-height:180px; order:-1; } }

/* KPI tiles */
.tiles { display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:12px; margin:2px 0 8px; }
@media (max-width: 1250px) { .tiles { grid-template-columns:repeat(3,minmax(0,1fr)); } }
@media (max-width: 640px) { .tiles { grid-template-columns:repeat(2,minmax(0,1fr)); } }
.tile { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:14px 16px; box-shadow:var(--shadow); }
.tile .l { font-size:12.5px; color:var(--ink2); font-weight:600; }
.tile .v { font-size:26px; font-weight:800; margin:3px 0 2px; color:var(--ink); letter-spacing:-.01em; }
.tile .v.neg { color:var(--neg); }
.tile .s { font-size:12px; color:var(--ink2); font-variant-numeric:tabular-nums; }

/* night vs day story cards */
.story { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin:12px 0 6px; }
@media (max-width: 900px) { .story { grid-template-columns:1fr; } }
.scard { display:grid; grid-template-columns:150px 1fr; background:var(--card); border:1px solid var(--line); border-radius:16px;
         overflow:hidden; box-shadow:var(--shadow); }
.scard .img { background-size:cover; background-position:center; min-height:140px; }
.scard .body { padding:12px 16px; }
.badge { display:inline-block; font-size:11.5px; font-weight:700; padding:3px 9px; border-radius:999px; color:#fff; }
.badge.night { background:var(--night); } .badge.day { background:var(--day); }
.scard .big { font-size:24px; font-weight:800; margin:6px 0 2px; } .scard .big.neg { color:var(--neg); } .scard .big.pos { color:var(--pos); }
.scard .big small { font-size:13px; color:var(--ink2); font-weight:600; }
.scard .meta { font-size:12.5px; color:var(--ink2); }
.scard .meta b { color:var(--ink); }

/* tabs as pills (Streamlit 1.65 markup: stTabs > [role=tablist] > stTab) */
[data-testid="stTabs"] [role="tablist"] { gap:6px; background:var(--card); padding:6px; border-radius:14px;
    border:1px solid var(--line); box-shadow:var(--shadow); margin-bottom:10px; }
[data-testid="stTab"] { padding:8px 14px !important; border-radius:10px; font-weight:600; border:none !important; }
[data-testid="stTab"]:hover { background:#eef2fb; }
[data-testid="stTab"][aria-selected="true"] { background:var(--navy); box-shadow:none !important; }
[data-testid="stTab"][aria-selected="true"] p { color:#fff !important; }
[data-testid="stTab"]::after, [data-testid="stTabs"] [role="tablist"]::after { display:none !important; }

/* bordered containers (st.container(border=True)) become cards */
[data-testid="stVerticalBlock"][data-test-scroll-behavior] { background:var(--card); border-radius:16px !important;
    border:1px solid var(--line) !important; box-shadow:var(--shadow); padding:16px 18px !important; }
.card-h { font-size:16px; font-weight:800; color:var(--ink); margin:0; }
.card-sub { font-size:12.5px; color:var(--ink2); margin:0 0 4px; }
.crumbs { font-size:13px; color:var(--ink2); margin:2px 0 10px; }
.crumbs span { background:#e6ecfa; color:var(--ink); border-radius:999px; padding:3px 10px; margin-left:6px; font-weight:600; }
.foot { font-size:12px; color:var(--ink2); margin-top:18px; line-height:1.5; }
</style>
"""


@lru_cache(maxsize=None)
def img_url(name: str) -> str:
    data = base64.b64encode((ASSETS / name).read_bytes()).decode()
    return f"data:image/jpeg;base64,{data}"


def hero(night_cm: float, day_cm: float, before_store: float, per_store_night: float, needed: float, rows: int) -> str:
    verdict = (f"Not yet: each night order loses ₹{abs(night_cm):,.2f}" if night_cm < 0
               else f"Yes: each night order earns ₹{night_cm:,.2f}")
    return f"""
<div class="hero">
  <div class="hero-text">
    <div class="hero-pill"><b>●</b> Zippto Night Owl · {rows:,} cleaned orders · 16 weeks</div>
    <h1>Are late-night orders making or losing money?</h1>
    <div class="hero-answer">{verdict}</div>
    <p>Before the fixed ₹2,300 cost of keeping a store open each night, a night order earns ₹{before_store:,.2f}.
       Stores average {per_store_night:.1f} night orders a night but need {needed:.1f} to cover that cost, so it is a volume problem, not a price problem.</p>
    <div class="hero-stats">
      <div class="hero-stat"><span>Night margin / order</span><b>−₹{abs(night_cm):,.2f}</b></div>
      <div class="hero-stat"><span>Day margin / order</span><b>₹{day_cm:,.2f}</b></div>
      <div class="hero-stat"><span>Break-even volume</span><b>{needed:.1f} / night</b></div>
    </div>
  </div>
  <div class="hero-img" role="img" aria-label="AI illustration of a late-night delivery rider" style="background-image:url('{img_url("hero.jpg")}')"></div>
</div>"""


def story(night: dict | None, day: dict | None) -> str:
    def card(kind, label, d, note):
        if not d:
            body = f'<span class="badge {kind}">{label}</span><div class="meta" style="margin-top:8px">No {kind} orders in this selection.</div>'
        else:
            cls = "neg" if d["cm"] < 0 else "pos"
            sign = "−" if d["cm"] < 0 else ""
            body = (f'<span class="badge {kind}">{label}</span>'
                    f'<div class="big {cls}">{sign}₹{abs(d["cm"]):,.2f} <small>per order</small></div>'
                    f'<div class="meta">Orders <b>{d["orders"]:,}</b> · Typical bill <b>₹{d["aov"]:,.2f}</b> · '
                    f'On time <b>{100 * d["on_time"]:.1f}%</b></div><div class="meta" style="margin-top:6px">{note}</div>')
        img = "night.jpg" if kind == "night" else "day.jpg"
        return f'<div class="scard"><div class="img" style="background-image:url(\'{img_url(img)}\')"></div><div class="body">{body}</div></div>'
    return ('<div class="story">'
            + card("night", "Night · 00–04 IST", night, "₹58 rider pay and the night store cost push it below zero.")
            + card("day", "Day · 06–24 IST", day, "Bigger baskets, ₹34–42 rider pay and no night store cost.")
            + "</div>")
