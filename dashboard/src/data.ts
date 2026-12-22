// Loads the compact columnar order file exported by src/export_dashboard_data.py
// and aggregates it for any filter selection. Every number on the dashboard comes
// from one pass over the cleaned, delivered orders, so the tiles, charts and table agree.

export interface Meta {
  rows: number
  columns: { name: string; type: string; offset: number }[]
  cities: string[]
  groups: string[]
  rider_cost_by_hour: number[]
  gross_margin_on_goods: number
  packaging_cost_per_order: number
  assigned_users: Record<string, number>
  store_nights: number
  night_store_cost_total: number
}

export interface Orders {
  meta: Meta
  n: number
  nCust: number
  gmv: Float32Array
  discount: Float32Array
  refund: Float32Array
  store_cost: Float32Array
  cust: Uint16Array
  city: Uint8Array
  hour: Uint8Array
  week: Uint8Array
  grp: Uint8Array
  fee: Uint8Array
  on_time: Uint8Array
  promised: Uint8Array
  delivered: Uint8Array
}

const CTORS = { float32: Float32Array, uint16: Uint16Array, uint8: Uint8Array } as const

// Reads a response body, reporting the bytes received so far.
async function readWithProgress(res: Response, onProgress?: (bytes: number) => void): Promise<ArrayBuffer> {
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  if (!res.body) return res.arrayBuffer()
  const chunks: Uint8Array<ArrayBuffer>[] = []
  let got = 0
  const reader = res.body.getReader()
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    chunks.push(value)
    got += value.length
    onProgress?.(got)
  }
  return new Blob(chunks).arrayBuffer()
}

export async function loadOrders(onProgress?: (bytes: number) => void): Promise<Orders> {
  const base = import.meta.env.BASE_URL
  // orders.dat is gzip-compressed. Check the gzip header ourselves, so it still works
  // when a host has already decompressed it in transit.
  const [meta, raw] = await Promise.all([
    fetch(`${base}data/meta.json`).then((r) => r.json() as Promise<Meta>),
    fetch(`${base}data/orders.dat`).then((r) => readWithProgress(r, onProgress)),
  ])
  const head = new Uint8Array(raw, 0, 2)
  const buf = head[0] === 0x1f && head[1] === 0x8b
    ? await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
    : raw
  const cols: Record<string, ArrayLike<number>> = {}
  for (const c of meta.columns) {
    const Ctor = CTORS[c.type as keyof typeof CTORS]
    cols[c.name] = new Ctor(buf, c.offset, meta.rows)
  }
  let nCust = 0
  const cust = cols.cust as Uint16Array
  for (let i = 0; i < cust.length; i++) if (cust[i] + 1 > nCust) nCust = cust[i] + 1
  return { meta, n: meta.rows, nCust, ...(cols as unknown as Omit<Orders, 'meta' | 'n' | 'nCust'>) }
}

// ---------------------------------------------------------------- filters
export const HOUR_BANDS = [
  { id: 0, label: 'Night 00–04', from: 0, to: 4 },
  { id: 1, label: 'Morning 04–10', from: 4, to: 10 },
  { id: 2, label: 'Midday 10–16', from: 10, to: 16 },
  { id: 3, label: 'Evening 16–22', from: 16, to: 22 },
  { id: 4, label: 'Late 22–24', from: 22, to: 24 },
]
export const bandOf = (h: number) => HOUR_BANDS.findIndex((b) => h >= b.from && h < b.to)

export interface Filters {
  weekFrom: number // 1..16
  weekTo: number
  cities: number[] // indices; empty = all
  bands: number[] // indices; empty = all
  group: -1 | 0 | 1 // -1 all, 0 control, 1 free_delivery
  hour: number | null // drill-down to one hour
}

export const LAUNCH_WEEK = 9

// ---------------------------------------------------------------- aggregates
export interface Acc {
  orders: number
  gmv: number
  refund: number
  discount: number
  fee: number
  netRevenue: number
  goodsMargin: number
  rider: number
  packaging: number
  store: number
  cm: number
  onTime: number
}
const acc = (): Acc => ({
  orders: 0, gmv: 0, refund: 0, discount: 0, fee: 0, netRevenue: 0, goodsMargin: 0,
  rider: 0, packaging: 0, store: 0, cm: 0, onTime: 0,
})

export interface Result {
  total: Acc
  byDN: [Acc, Acc] // 0 day, 1 night
  byWeekDN: Acc[][] // [week 1..16][dn]
  byHour: Acc[]
  byCityDN: Acc[][] // [city][dn]
  byCityBand: Acc[][] // [city][band]
  customers: number
  repeatCustomers: number
  nightCustomers: number
  nightRepeatCustomers: number
  exp: ExpResult
}

export interface ExpGroup {
  assigned: number
  nightOrders: number
  sumSq: number // sum over users of (night orders)^2, for the CI
  converted: number
  byWeek: number[] // night orders per week index 0..15
}
export interface ExpResult {
  groups: [ExpGroup, ExpGroup] // control, free_delivery
}

function add(a: Acc, gmv: number, disc: number, fee: number, refund: number, goods: number,
  rider: number, pack: number, store: number, onTime: number) {
  a.orders++
  a.gmv += gmv
  a.discount += disc
  a.fee += fee
  a.refund += refund
  a.goodsMargin += goods
  a.netRevenue += goods + fee
  a.rider += rider
  a.packaging += pack
  a.store += store
  a.cm += goods + fee - rider - pack - store
  a.onTime += onTime
}

// scratch buffers reused across passes
let custAll: Uint16Array | null = null
let custNight: Uint16Array | null = null
let custExp: Uint16Array | null = null
let custGrp: Int8Array | null = null

export function aggregate(o: Orders, f: Filters): Result {
  const total = acc()
  const byDN: [Acc, Acc] = [acc(), acc()]
  const byWeekDN = Array.from({ length: 16 }, () => [acc(), acc()])
  const byHour = Array.from({ length: 24 }, acc)
  const byCityDN = o.meta.cities.map(() => [acc(), acc()])
  const byCityBand = o.meta.cities.map(() => HOUR_BANDS.map(acc))
  if (!custAll || custAll.length !== o.nCust) {
    custAll = new Uint16Array(o.nCust)
    custNight = new Uint16Array(o.nCust)
    custExp = new Uint16Array(o.nCust)
    custGrp = new Int8Array(o.nCust)
  }
  custAll.fill(0)
  custNight!.fill(0)
  custExp!.fill(0)

  const cityOk = new Uint8Array(o.meta.cities.length).fill(f.cities.length ? 0 : 1)
  f.cities.forEach((c) => (cityOk[c] = 1))
  const hourOk = new Uint8Array(24)
  for (let h = 0; h < 24; h++) {
    const bandOk = !f.bands.length || f.bands.includes(bandOf(h))
    hourOk[h] = bandOk && (f.hour === null || f.hour === h) ? 1 : 0
  }
  const gm = o.meta.gross_margin_on_goods
  const pack = o.meta.packaging_cost_per_order
  const riderBy = o.meta.rider_cost_by_hour
  const expByWeek = [new Array(16).fill(0), new Array(16).fill(0)]
  const expOrders = [0, 0]

  for (let i = 0; i < o.n; i++) {
    const city = o.city[i]
    if (!cityOk[city]) continue
    const h = o.hour[i]
    if (!hourOk[h]) continue
    const w = o.week[i]
    if (w < f.weekFrom || w > f.weekTo) continue
    const g = o.grp[i]
    const c = o.cust[i]
    const night = h < 4 ? 1 : 0
    // experiment panel ignores the group filter (it compares the two groups)
    if (night && w >= LAUNCH_WEEK) {
      expOrders[g]++
      expByWeek[g][w - 1]++
      custExp![c]++
      custGrp![c] = g
    }
    if (f.group !== -1 && g !== f.group) continue

    const gmv = o.gmv[i], disc = o.discount[i], fee = o.fee[i], refund = o.refund[i]
    const goods = gm * (gmv - disc)
    const rider = riderBy[h], store = o.store_cost[i], onTime = o.on_time[i]
    add(total, gmv, disc, fee, refund, goods, rider, pack, store, onTime)
    add(byDN[night], gmv, disc, fee, refund, goods, rider, pack, store, onTime)
    add(byWeekDN[w - 1][night], gmv, disc, fee, refund, goods, rider, pack, store, onTime)
    add(byHour[h], gmv, disc, fee, refund, goods, rider, pack, store, onTime)
    add(byCityDN[city][night], gmv, disc, fee, refund, goods, rider, pack, store, onTime)
    add(byCityBand[city][bandOf(h)], gmv, disc, fee, refund, goods, rider, pack, store, onTime)
    custAll[c]++
    if (night) custNight![c]++
  }

  let customers = 0, repeatCustomers = 0, nightCustomers = 0, nightRepeatCustomers = 0
  const sumSq = [0, 0], converted = [0, 0]
  for (let c = 0; c < o.nCust; c++) {
    const a = custAll[c]
    if (a) { customers++; if (a >= 2) repeatCustomers++ }
    const nn = custNight![c]
    if (nn) { nightCustomers++; if (nn >= 2) nightRepeatCustomers++ }
    const e = custExp![c]
    if (e) { sumSq[custGrp![c]] += e * e; converted[custGrp![c]]++ }
  }
  const cityNames = f.cities.length ? f.cities.map((i) => o.meta.cities[i]) : o.meta.cities
  const assigned = [0, 1].map((g) =>
    cityNames.reduce((s, name) => s + (o.meta.assigned_users[`${name}|${o.meta.groups[g]}`] ?? 0), 0))
  const exp: ExpResult = {
    groups: [0, 1].map((g) => ({
      assigned: assigned[g], nightOrders: expOrders[g], sumSq: sumSq[g], converted: converted[g],
      byWeek: expByWeek[g],
    })) as [ExpGroup, ExpGroup],
  }
  return { total, byDN, byWeekDN, byHour, byCityDN, byCityBand, customers, repeatCustomers,
    nightCustomers, nightRepeatCustomers, exp }
}

// Lift of free_delivery over control in night orders per assigned user, with a
// 95% CI from the delta method on the log ratio (users with no orders count as 0).
export function lift(exp: ExpResult) {
  const [c, t] = exp.groups
  if (!c.assigned || !t.assigned || !c.nightOrders || !t.nightOrders) return null
  const stat = (g: ExpGroup) => {
    const m = g.nightOrders / g.assigned
    const v = (g.sumSq - g.assigned * m * m) / (g.assigned - 1) / g.assigned
    return { m, v }
  }
  const sc = stat(c), st = stat(t)
  const se = Math.sqrt(st.v / st.m ** 2 + sc.v / sc.m ** 2)
  const l = Math.log(st.m / sc.m)
  const z = l / se
  const p = 2 * (1 - normCdf(Math.abs(z)))
  return { control: sc.m, treatment: st.m, lift: Math.exp(l) - 1,
    lo: Math.exp(l - 1.96 * se) - 1, hi: Math.exp(l + 1.96 * se) - 1, p }
}

function normCdf(x: number) {
  // Abramowitz-Stegun 7.1.26
  const t = 1 / (1 + 0.3275911 * x / Math.SQRT2)
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t
    * Math.exp(-(x * x) / 2)
  return 0.5 * (1 + y)
}

// ---------------------------------------------------------------- formatting
const inr0 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 })
const inr2 = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const fmtInt = (x: number) => inr0.format(x)
export const fmtRs = (x: number) => `₹${inr2.format(x)}`
export const fmtRsSigned = (x: number) => `${x < 0 ? '−' : ''}₹${inr2.format(Math.abs(x))}`
export const fmtPct = (x: number, d = 1) => `${(100 * x).toFixed(d)}%`
export function fmtRsCompact(x: number) {
  const a = Math.abs(x), s = x < 0 ? '−' : ''
  if (a >= 1e7) return `${s}₹${(a / 1e7).toFixed(2)} Cr`
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(2)} L`
  return `${s}₹${inr0.format(a)}`
}
export const per = (a: Acc, k: keyof Acc) => (a.orders ? (a[k] as number) / a.orders : NaN)
export const weekLabel = (w: number) => {
  const d = new Date(Date.UTC(2026, 7, 3 + (w - 1) * 7))
  return `W${w} · ${d.getUTCDate()} ${d.toLocaleString('en-GB', { month: 'short', timeZone: 'UTC' })}`
}
