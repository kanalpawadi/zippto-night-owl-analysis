// First thing a visitor sees, before the 2 MB order file arrives. The same markup is baked into
// index.html at build time (vite.config.ts) and reused by LoadingScreen, so nothing jumps.
// The numbers come from src/headline.json, written by src/export_dashboard_data.py.
export interface Headline {
  orders_total: number
  night_margin: number
  day_margin: number
  night_margin_before_store: number
  store_cost_per_night: number
  orders_per_store_night: number
  breakeven_orders: number
  data_bytes: number
}

const rs = (x: number, d = 2) =>
  `${x < 0 ? '−' : ''}₹${Math.abs(x).toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })}`

export function headlineHtml(h: Headline): string {
  const loss = h.night_margin < 0
  const stat = (label: string, value: string) => `<div class="ls-stat"><span>${label}</span><b>${value}</b></div>`
  return `<header class="hero ls-hero"><div class="hero-content">
<div class="hero-pill"><span class="hero-dot"></span>Zippto Night Owl · ${h.orders_total.toLocaleString('en-US')} real orders</div>
<h1>Are late-night orders making money?</h1>
<div class="hero-answer ${loss ? 'loss' : 'profit'}">${loss ? 'Not yet — each night order loses' : 'Yes — each night order earns'} ${rs(Math.abs(h.night_margin))}.</div>
<p>Before the ${rs(h.store_cost_per_night, 0)} nightly cost of keeping a store open, a night order earns ${rs(h.night_margin_before_store)}. Too few orders share that cost.</p>
<div class="ls-stats">${stat('Night, per order', rs(h.night_margin))}${stat('Day, per order', rs(h.day_margin))}${stat('Orders per store, per night', h.orders_per_store_night.toFixed(1))}${stat('Needed to break even', h.breakeven_orders.toFixed(1))}</div>
</div></header>`
}
