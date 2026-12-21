import { useEffect, useMemo, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import {
  aggregate, fmtInt, fmtPct, fmtRs, fmtRsCompact, fmtRsSigned, HOUR_BANDS, LAUNCH_WEEK, lift, loadOrders, per,
  weekLabel, type Acc, type Filters, type Orders, type Result,
} from './data'

const C = {
  night: 'var(--series-1)', day: 'var(--series-2)', control: 'var(--series-3)', free: 'var(--series-4)',
  grid: 'var(--grid)', axis: 'var(--axis)', text2: 'var(--text-secondary)', ref: 'var(--ref)',
  pos: 'var(--div-pos)', neg: 'var(--div-neg)',
}
const ALL: Filters = { weekFrom: 1, weekTo: 16, cities: [], bands: [], group: -1, hour: null }
const SINCE_LAUNCH: Filters = { ...ALL, weekFrom: LAUNCH_WEEK }
const tick = { fill: 'var(--text-secondary)', fontSize: 12 }
const rsAxis = (x: number) => `${x < 0 ? '−' : ''}₹${Math.abs(x)}`

type MetricKey = 'orders' | 'gmv' | 'aov' | 'cm' | 'ontime'
const METRICS: Record<MetricKey, { label: string; of: (a: Acc) => number; fmt: (x: number) => string; axis: (x: number) => string }> = {
  orders: { label: 'Orders', of: (a) => a.orders, fmt: fmtInt, axis: (x) => (x >= 1000 ? `${x / 1000}K` : `${x}`) },
  gmv: { label: 'Net GMV', of: (a) => a.gmv - a.refund, fmt: fmtRsCompact, axis: (x) => fmtRsCompact(x) },
  aov: { label: 'AOV (GMV per order)', of: (a) => per(a, 'gmv'), fmt: fmtRs, axis: (x) => `₹${x}` },
  cm: { label: 'Margin per order', of: (a) => per(a, 'cm'), fmt: fmtRsSigned, axis: rsAxis },
  ontime: { label: 'On-time %', of: (a) => per(a, 'onTime'), fmt: (x) => fmtPct(x), axis: (x) => `${Math.round(x * 100)}%` },
}

export default function App() {
  const [orders, setOrders] = useState<Orders | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [f, setF] = useState<Filters>(SINCE_LAUNCH)
  const [theme, setTheme] = useState<'light' | 'dark' | null>(null)

  useEffect(() => { loadOrders().then(setOrders).catch((e) => setError(String(e))) }, [])
  useEffect(() => { if (theme) document.documentElement.dataset.theme = theme }, [theme])
  const r = useMemo(() => (orders ? aggregate(orders, f) : null), [orders, f])

  if (error) return <div className="loading">Could not load data: {error}</div>
  if (!orders || !r) return <div className="loading">Loading 316,981 cleaned orders…</div>

  const set = (patch: Partial<Filters>) => setF((p) => ({ ...p, ...patch }))
  const toggle = (arr: number[], v: number) => (arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v].sort())
  const isDark = theme ? theme === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches

  return (
    <div className="app">
      <header className="top">
        <div>
          <h1>Zippto Night Owl: are late-night orders making or losing money?</h1>
          <p>
            Cleaned, delivered orders from 3 Aug to 22 Nov 2026. Night means 00:00–04:00 IST, and night delivery launched in week 9 (28 Sep).
            Margin per order = 22% × (GMV − discount) + delivery fee − rider cost − ₹7 packaging − night store cost
            (₹2,300 per night-enabled store per night). Click any bar, point or table row to drill down.
          </p>
        </div>
        <button className="chip" onClick={() => setTheme(isDark ? 'light' : 'dark')} aria-label="Toggle dark mode">
          {isDark ? '☀ Light' : '☾ Dark'}
        </button>
      </header>

      <div className="filters" role="toolbar" aria-label="Filters">
        <div className="fgroup">
          <span className="flabel">Weeks</span>
          <button className="chip" aria-pressed={f.weekFrom === 1 && f.weekTo === 16} onClick={() => set({ weekFrom: 1, weekTo: 16 })}>All 16</button>
          <button className="chip" aria-pressed={f.weekFrom === 1 && f.weekTo === 8} onClick={() => set({ weekFrom: 1, weekTo: 8 })}>Pre-launch</button>
          <button className="chip" aria-pressed={f.weekFrom === 9 && f.weekTo === 16} onClick={() => set({ weekFrom: 9, weekTo: 16 })}>Since launch</button>
          <select className="sel" aria-label="From week" value={f.weekFrom} onChange={(e) => set({ weekFrom: +e.target.value, weekTo: Math.max(+e.target.value, f.weekTo) })}>
            {range(1, 16).map((w) => <option key={w} value={w}>{weekLabel(w)}</option>)}
          </select>
          <span className="flabel">to</span>
          <select className="sel" aria-label="To week" value={f.weekTo} onChange={(e) => set({ weekTo: +e.target.value, weekFrom: Math.min(+e.target.value, f.weekFrom) })}>
            {range(1, 16).map((w) => <option key={w} value={w}>{weekLabel(w)}</option>)}
          </select>
        </div>
        <div className="fgroup">
          <span className="flabel">City</span>
          {orders.meta.cities.map((c, i) => (
            <button key={c} className="chip" aria-pressed={f.cities.includes(i)} onClick={() => set({ cities: toggle(f.cities, i) })}>{c}</button>
          ))}
        </div>
        <div className="fgroup">
          <span className="flabel">Hour band</span>
          {HOUR_BANDS.map((b) => (
            <button key={b.id} className="chip" aria-pressed={f.bands.includes(b.id)} onClick={() => set({ bands: toggle(f.bands, b.id), hour: null })}>{b.label}</button>
          ))}
        </div>
        <div className="fgroup">
          <span className="flabel">Experiment group</span>
          <select className="sel" aria-label="Experiment group" value={f.group} onChange={(e) => set({ group: +e.target.value as Filters['group'] })}>
            <option value={-1}>All users</option>
            <option value={1}>Free delivery</option>
            <option value={0}>Control</option>
          </select>
        </div>
        <button className="linkbtn" onClick={() => setF(SINCE_LAUNCH)}>Reset</button>
      </div>

      <Crumbs f={f} orders={orders} set={set} />
      <Tiles r={r} />

      <div className="grid">
        <TrendCard r={r} f={f} onWeek={(w) => set({ weekFrom: w, weekTo: w })} />
        <WaterfallCard r={r} />
        <HourCard r={r} f={f} onHour={(h) => set({ hour: f.hour === h ? null : h })} />
        <CityCard r={r} orders={orders} onCity={(i) => set({ cities: [i] })} />
        <ExperimentCard r={r} f={f} />
        <BreakdownCard r={r} orders={orders} onDrill={(city, band) => set({ cities: [city], bands: band === null ? [] : [band], hour: null })} />
      </div>

      <footer>
        Source: Zippto Night Owl dataset v1.1, cleaned by <code>sql/01_clean.sql</code> (duplicates, UTC timestamps, city spellings, test orders,
        refunds and cancellations handled). Refunds are netted against their original order. Night store cost is allocated to night orders
        by store-night. Its total over the period is {fmtRs(orders.meta.night_store_cost_total)} ({fmtInt(orders.meta.store_nights)} store-nights).
      </footer>
    </div>
  )
}

const range = (a: number, b: number) => Array.from({ length: b - a + 1 }, (_, i) => a + i)

// ------------------------------------------------------------------ breadcrumbs
function Crumbs({ f, orders, set }: { f: Filters; orders: Orders; set: (p: Partial<Filters>) => void }) {
  const items: { label: string; clear: Partial<Filters> }[] = []
  if (!(f.weekFrom === 1 && f.weekTo === 16))
    items.push({ label: f.weekFrom === f.weekTo ? weekLabel(f.weekFrom) : `Weeks ${f.weekFrom}–${f.weekTo}`, clear: { weekFrom: 1, weekTo: 16 } })
  if (f.cities.length) items.push({ label: f.cities.map((i) => orders.meta.cities[i]).join(', '), clear: { cities: [] } })
  if (f.bands.length) items.push({ label: f.bands.map((b) => HOUR_BANDS[b].label).join(', '), clear: { bands: [] } })
  if (f.hour !== null) items.push({ label: `Hour ${String(f.hour).padStart(2, '0')}:00`, clear: { hour: null } })
  if (f.group !== -1) items.push({ label: f.group === 1 ? 'Free delivery' : 'Control', clear: { group: -1 } })
  return (
    <div className="crumbs" aria-live="polite">
      <span>Showing:</span>
      {items.length ? items.map((it) => (
        <span className="crumb" key={it.label}>{it.label}<button aria-label={`Remove ${it.label}`} onClick={() => set(it.clear)}>×</button></span>
      )) : <span className="crumb">All orders, all 16 weeks</span>}
    </div>
  )
}

// ------------------------------------------------------------------ stat tiles
function Tiles({ r }: { r: Result }) {
  const [d, n] = r.byDN
  const t = r.total
  const cm = per(t, 'cm')
  const sub = (fmt: (x: number) => string, k: (a: Acc) => number) =>
    `Night ${n.orders ? fmt(k(n)) : '–'} · Day ${d.orders ? fmt(k(d)) : '–'}`
  return (
    <div className="tiles">
      <Tile label="Delivered orders" value={fmtInt(t.orders)} sub={`Night share ${t.orders ? fmtPct(n.orders / t.orders, 2) : '–'}`} />
      <Tile label="Net GMV (after refunds)" value={fmtRsCompact(t.gmv - t.refund)} sub={`Refund rate ${t.gmv ? fmtPct(t.refund / t.gmv, 2) : '–'}`} />
      <Tile label="AOV" value={t.orders ? fmtRs(per(t, 'gmv')) : '–'} sub={sub(fmtRs, (a) => per(a, 'gmv'))} />
      <Tile label="Margin per order" value={t.orders ? fmtRsSigned(cm) : '–'} valueClass={cm < 0 ? 'neg' : ''}
        sub={sub(fmtRsSigned, (a) => per(a, 'cm'))} />
      <Tile label="Repeat rate" value={r.customers ? fmtPct(r.repeatCustomers / r.customers) : '–'}
        sub={`Night repeat ${r.nightCustomers ? fmtPct(r.nightRepeatCustomers / r.nightCustomers, 2) : '–'} (2+ night orders)`} />
      <Tile label="On-time %" value={t.orders ? fmtPct(per(t, 'onTime')) : '–'} sub={sub((x) => fmtPct(x), (a) => per(a, 'onTime'))} />
    </div>
  )
}
function Tile({ label, value, sub, valueClass = '' }: { label: string; value: string; sub: string; valueClass?: string }) {
  return (
    <div className="tile">
      <div className="label">{label}</div>
      <div className={`value ${valueClass}`}>{value}</div>
      <div className="sub">{sub}</div>
    </div>
  )
}

// ------------------------------------------------------------------ tooltip
interface TTRow { key: string; color: string; value: string; line?: boolean }
function TT({ title, rows }: { title: string; rows: TTRow[] }) {
  return (
    <div className="tt">
      <div className="tt-title">{title}</div>
      {rows.map((row) => (
        <div className="tt-row" key={row.key}>
          <span className="tt-key"><span className={row.line ? 'key-line' : 'key-rect'} style={{ background: row.color }} />{row.key}</span>
          <b>{row.value}</b>
        </div>
      ))}
    </div>
  )
}

// ------------------------------------------------------------------ trend
function TrendCard({ r, f, onWeek }: { r: Result; f: Filters; onWeek: (w: number) => void }) {
  const [m, setM] = useState<MetricKey>('cm')
  const M = METRICS[m]
  const data = range(f.weekFrom, f.weekTo).map((w) => {
    const [d, n] = r.byWeekDN[w - 1]
    return { week: w, Day: d.orders ? M.of(d) : null, Night: n.orders ? M.of(n) : null }
  })
  return (
    <section className="card span-7">
      <div className="card-head">
        <div>
          <h2>{M.label} by week: night vs day</h2>
          <p className="hint">Click a week to drill into it.</p>
        </div>
        <select className="sel" aria-label="Trend metric" value={m} onChange={(e) => setM(e.target.value as MetricKey)}>
          {Object.entries(METRICS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
      </div>
      <div className="legend">
        <span><i className="key-line" style={{ background: C.night }} />Night 00–04</span>
        <span><i className="key-line" style={{ background: C.day }} />Day</span>
      </div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 8 }}
          onClick={(s) => { const i = Number(s?.activeTooltipIndex); if (!Number.isNaN(i) && data[i]) onWeek(data[i].week) }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="week" tick={tick} tickFormatter={(w) => `W${w}`} stroke={C.axis} tickLine={false} />
          <YAxis tick={tick} tickFormatter={M.axis} stroke={C.axis} tickLine={false} axisLine={false} width={64} />
          {m === 'cm' && <ReferenceLine y={0} stroke={C.axis} />}
          {f.weekFrom <= LAUNCH_WEEK && f.weekTo >= LAUNCH_WEEK && (
            <ReferenceLine x={LAUNCH_WEEK} stroke={C.ref} strokeDasharray="6 4" strokeWidth={1.5}
              label={{ value: 'Night launch', position: 'insideTopLeft', fill: 'var(--text-secondary)', fontSize: 11 }} />
          )}
          <Tooltip cursor={{ stroke: C.axis, strokeWidth: 1 }} content={({ active, payload, label }) => active && payload?.length ? (
            <TT title={weekLabel(Number(label))} rows={payload.filter((p) => p.value != null).map((p) => ({
              key: String(p.name), color: p.name === 'Night' ? C.night : C.day, value: M.fmt(Number(p.value)), line: true,
            }))} />) : null} />
          <Line type="linear" dataKey="Day" stroke={C.day} strokeWidth={2} dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: 'var(--surface-1)' }} connectNulls={false} isAnimationActive={false} />
          <Line type="linear" dataKey="Night" stroke={C.night} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface-1)', fill: C.night }} activeDot={{ r: 5, strokeWidth: 2, stroke: 'var(--surface-1)' }} connectNulls={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </section>
  )
}

// ------------------------------------------------------------------ waterfall
function WaterfallCard({ r }: { r: Result }) {
  const [which, setWhich] = useState<0 | 1 | 2>(1)
  const a = which === 2 ? r.total : r.byDN[which]
  const steps = a.orders ? [
    { label: 'GMV', v: per(a, 'gmv'), kind: 'ref' as const },
    { label: '− Discount', v: -per(a, 'discount'), kind: 'ref' as const },
    { label: '22% goods margin', v: per(a, 'goodsMargin'), kind: 'step' as const },
    { label: '+ Delivery fee', v: per(a, 'fee'), kind: 'step' as const },
    { label: '− Rider cost', v: -per(a, 'rider'), kind: 'step' as const },
    { label: '− Packaging', v: -per(a, 'packaging'), kind: 'step' as const },
    { label: '− Night store cost', v: -per(a, 'store'), kind: 'step' as const },
  ] : []
  // waterfall over the margin steps; GMV and discount shown as reference context
  let run = 0
  const bars = steps.filter((s) => s.kind === 'step').map((s) => { const from = run; run += s.v; return { ...s, from, to: run } })
  const cm = run
  const lo = Math.min(0, ...bars.map((b) => Math.min(b.from, b.to)))
  const hi = Math.max(...bars.map((b) => Math.max(b.from, b.to)), 1)
  const pct = (x: number) => `${((x - lo) / (hi - lo)) * 100}%`
  return (
    <section className="card span-5">
      <div className="card-head">
        <div>
          <h2>Margin build-up per order</h2>
          <p className="hint">Average per delivered order in the current selection.</p>
        </div>
        <div className="wf-tabs" role="tablist">
          {(['Day', 'Night', 'All'] as const).map((l, i) => (
            <button key={l} className="chip" role="tab" aria-pressed={which === i} onClick={() => setWhich(i as 0 | 1 | 2)}>{l}</button>
          ))}
        </div>
      </div>
      {!a.orders ? <p className="note">No orders in this selection.</p> : (
        <div className="wf">
          {steps.filter((s) => s.kind === 'ref').map((s) => (
            <Row key={s.label} label={s.label} value={fmtRsSigned(s.v)} />
          ))}
          {bars.map((b) => (
            <Row key={b.label} label={b.label} value={fmtRsSigned(b.v)}>
              <div className="zero" style={{ left: pct(0) }} />
              <div className="bar" style={{ left: pct(Math.min(b.from, b.to)), width: `calc(${pct(Math.max(b.from, b.to))} - ${pct(Math.min(b.from, b.to))})`, background: b.v >= 0 ? C.pos : C.neg }} />
            </Row>
          ))}
          <Row label="= Contribution margin" total value={fmtRsSigned(cm)} valueClass={cm < 0 ? 'neg' : 'pos'}>
            <div className="zero" style={{ left: pct(0) }} />
            <div className="bar" style={{ left: pct(Math.min(0, cm)), width: `calc(${pct(Math.max(0, cm))} - ${pct(Math.min(0, cm))})`, background: 'var(--text-primary)' }} />
          </Row>
        </div>
      )}
      <p className="note">
        {a.orders ? (cm < 0
          ? `Each order here loses ${fmtRs(-cm)}. Before night store cost it makes ${fmtRsSigned(cm + per(a, 'store'))}.`
          : `Each order here earns ${fmtRs(cm)}.`) : ''}
      </p>
    </section>
  )
}
function Row({ label, value, children, total, valueClass = '' }: { label: string; value: string; children?: React.ReactNode; total?: boolean; valueClass?: string }) {
  return (<>
    <div className={`lbl ${total ? 'total' : ''}`}>{label}</div>
    <div className="track">{children}</div>
    <div className={`val ${valueClass}`} style={total ? { fontWeight: 600 } : undefined}>{value}</div>
  </>)
}

// rounded data-end, square at the baseline, for positive or negative values
function SignedBar(props: { x?: number; y?: number; width?: number; height?: number; fill?: string; value?: number | number[]; opacity?: number }) {
  const { x = 0, y = 0, width = 0, fill } = props
  let { height = 0 } = props
  const v = Array.isArray(props.value) ? props.value[1] - props.value[0] : props.value ?? 0
  const top = Math.min(y, y + height)
  height = Math.abs(height)
  if (height < 0.5) return null
  const rr = Math.min(4, height, width / 2)
  const neg = v < 0
  const d = neg
    ? `M${x},${top} h${width} v${height - rr} q0,${rr} ${-rr},${rr} h${-(width - 2 * rr)} q${-rr},0 ${-rr},${-rr} Z`
    : `M${x},${top + height} v${-(height - rr)} q0,${-rr} ${rr},${-rr} h${width - 2 * rr} q${rr},0 ${rr},${rr} v${height - rr} Z`
  return <path d={d} fill={fill} opacity={props.opacity} />
}

// ------------------------------------------------------------------ by hour
function HourCard({ r, f, onHour }: { r: Result; f: Filters; onHour: (h: number) => void }) {
  const data = range(0, 23).map((h) => ({ hour: h, cm: r.byHour[h].orders ? per(r.byHour[h], 'cm') : null, orders: r.byHour[h].orders, a: r.byHour[h] }))
  return (
    <section className="card span-6">
      <h2>Margin per order by hour of day (IST)</h2>
      <p className="hint">Night hours lose money once the store cost is included. Click an hour to drill into it; click it again to clear. No orders are placed 04:00–06:00.</p>
      <div className="legend">
        <span><i className="key-rect" style={{ background: C.night }} />Night hour</span>
        <span><i className="key-rect" style={{ background: C.day }} />Day hour</span>
      </div>
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={data} margin={{ top: 10, right: 8, bottom: 0, left: 8 }} barCategoryGap={2}
          onClick={(s) => { const i = Number(s?.activeTooltipIndex); if (!Number.isNaN(i) && data[i]?.orders) onHour(data[i].hour) }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="hour" tick={tick} tickFormatter={(h) => String(h).padStart(2, '0')} stroke={C.axis} tickLine={false} interval={1} />
          <YAxis tick={tick} tickFormatter={rsAxis} stroke={C.axis} tickLine={false} axisLine={false} width={52} />
          <ReferenceLine y={0} stroke={C.axis} />
          <Tooltip cursor={{ fill: 'var(--wash)' }} content={({ active, payload }) => {
            if (!active || !payload?.length) return null
            const p = payload[0].payload as (typeof data)[number]
            return <TT title={`${String(p.hour).padStart(2, '0')}:00–${String(p.hour + 1).padStart(2, '0')}:00`} rows={[
              { key: 'Margin / order', color: p.hour < 4 ? C.night : C.day, value: p.cm == null ? '–' : fmtRsSigned(p.cm) },
              { key: 'Orders', color: 'transparent', value: fmtInt(p.orders) },
              { key: 'Rider cost', color: 'transparent', value: p.orders ? fmtRs(per(p.a, 'rider')) : '–' },
              { key: 'Store cost / order', color: 'transparent', value: p.orders ? fmtRs(per(p.a, 'store')) : '–' },
            ]} />
          }} />
          <Bar dataKey="cm" maxBarSize={24} isAnimationActive={false}
            shape={(props: unknown) => {
              const p = props as { payload: (typeof data)[number] }
              const sel = f.hour === null || f.hour === p.payload.hour
              return <SignedBar {...(props as object)} fill={p.payload.hour < 4 ? C.night : C.day} opacity={sel ? 1 : 0.35} />
            }} />
        </BarChart>
      </ResponsiveContainer>
    </section>
  )
}

// ------------------------------------------------------------------ by city
function CityCard({ r, orders, onCity }: { r: Result; orders: Orders; onCity: (i: number) => void }) {
  const data = orders.meta.cities.map((c, i) => {
    const [d, n] = r.byCityDN[i]
    return { city: c, i, Day: d.orders ? per(d, 'cm') : null, Night: n.orders ? per(n, 'cm') : null, d, n }
  })
  return (
    <section className="card span-6">
      <h2>Margin per order by city</h2>
      <p className="hint">Every city loses money at night. Gurugram and Hyderabad have about half Bengaluru's night volume, so each order carries twice the store cost. Click a city to drill into it.</p>
      <div className="legend">
        <span><i className="key-rect" style={{ background: C.night }} />Night</span>
        <span><i className="key-rect" style={{ background: C.day }} />Day</span>
      </div>
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={data} margin={{ top: 10, right: 8, bottom: 0, left: 8 }} barGap={2} barCategoryGap="28%"
          onClick={(s) => { const i = Number(s?.activeTooltipIndex); if (!Number.isNaN(i) && data[i]) onCity(data[i].i) }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="city" tick={tick} stroke={C.axis} tickLine={false} />
          <YAxis tick={tick} tickFormatter={rsAxis} stroke={C.axis} tickLine={false} axisLine={false} width={52} />
          <ReferenceLine y={0} stroke={C.axis} />
          <Tooltip cursor={{ fill: 'var(--wash)' }} content={({ active, payload }) => {
            if (!active || !payload?.length) return null
            const p = payload[0].payload as (typeof data)[number]
            return <TT title={p.city} rows={[
              { key: 'Night margin / order', color: C.night, value: p.Night == null ? '–' : fmtRsSigned(p.Night) },
              { key: 'Day margin / order', color: C.day, value: p.Day == null ? '–' : fmtRsSigned(p.Day) },
              { key: 'Night orders', color: 'transparent', value: fmtInt(p.n.orders) },
              { key: 'Night store cost / order', color: 'transparent', value: p.n.orders ? fmtRs(per(p.n, 'store')) : '–' },
            ]} />
          }} />
          <Bar dataKey="Night" fill={C.night} maxBarSize={24} isAnimationActive={false} shape={(p: unknown) => <SignedBar {...(p as object)} fill={C.night} />} />
          <Bar dataKey="Day" fill={C.day} maxBarSize={24} isAnimationActive={false} shape={(p: unknown) => <SignedBar {...(p as object)} fill={C.day} />} />
        </BarChart>
      </ResponsiveContainer>
    </section>
  )
}

// ------------------------------------------------------------------ experiment
function ExperimentCard({ r, f }: { r: Result; f: Filters }) {
  const [c, t] = r.exp.groups
  const L = lift(r.exp)
  const weeks = range(Math.max(LAUNCH_WEEK, f.weekFrom), f.weekTo)
  const data = weeks.map((w) => ({
    week: w,
    Control: c.assigned ? c.byWeek[w - 1] / c.assigned : null,
    'Free delivery': t.assigned ? t.byWeek[w - 1] / t.assigned : null,
  }))
  return (
    <section className="card span-12">
      <h2>Experiment: night orders per assigned user</h2>
      <p className="hint">Free night delivery (₹0) vs control (₹25 fee). Users are randomised 50/50, and every assigned user counts, ordering or not. The group filter does not apply here.</p>
      {weeks.length === 0 || !L ? <p className="note">Pick weeks from 9 onward, with night hours included, to see the experiment.</p> : (<>
        <div className="exp-stats">
          <div>Free delivery<b>{L.treatment.toFixed(4)}</b>{fmtInt(t.nightOrders)} orders / {fmtInt(t.assigned)} users</div>
          <div>Control<b>{L.control.toFixed(4)}</b>{fmtInt(c.nightOrders)} orders / {fmtInt(c.assigned)} users</div>
          <div>Lift<b className={L.lift >= 0 ? '' : 'neg'}>{L.lift >= 0 ? '+' : ''}{fmtPct(L.lift, 1)}</b>
            95% CI {fmtPct(L.lo, 1)} to {fmtPct(L.hi, 1)} · p {L.p < 0.001 ? '< 0.001' : `= ${L.p.toFixed(3)}`}</div>
        </div>
        <div className="legend">
          <span><i className="key-line" style={{ background: C.free }} />Free delivery</span>
          <span><i className="key-line" style={{ background: C.control }} />Control</span>
        </div>
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 8 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="week" tick={tick} tickFormatter={(w) => `W${w}`} stroke={C.axis} tickLine={false} />
            <YAxis tick={tick} tickFormatter={(x) => x.toFixed(3)} stroke={C.axis} tickLine={false} axisLine={false} width={52} domain={[0, 'auto']} />
            <Tooltip cursor={{ stroke: C.axis }} content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null
              const p = payload[0].payload as (typeof data)[number]
              const l = p.Control ? (p['Free delivery']! / p.Control - 1) : NaN
              return <TT title={weekLabel(Number(label))} rows={[
                { key: 'Free delivery', color: C.free, value: p['Free delivery']?.toFixed(4) ?? '–', line: true },
                { key: 'Control', color: C.control, value: p.Control?.toFixed(4) ?? '–', line: true },
                { key: 'Lift', color: 'transparent', value: Number.isFinite(l) ? `${l >= 0 ? '+' : ''}${fmtPct(l)}` : '–' },
              ]} />
            }} />
            <Line type="linear" dataKey="Free delivery" stroke={C.free} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface-1)', fill: C.free }} isAnimationActive={false} />
            <Line type="linear" dataKey="Control" stroke={C.control} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface-1)', fill: C.control }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
        <p className="note">The lift is large in week 9 and close to zero by week 16, which is a novelty effect. Conversion (users with ≥1 night order): free delivery {fmtPct(t.converted / t.assigned)} vs control {fmtPct(c.converted / c.assigned)}.</p>
      </>)}
    </section>
  )
}

// ------------------------------------------------------------------ drill-down table
function BreakdownCard({ r, orders, onDrill }: { r: Result; orders: Orders; onDrill: (city: number, band: number | null) => void }) {
  const rows: { key: string; city: number; band: number | null; a: Acc }[] = []
  orders.meta.cities.forEach((name, ci) => {
    const cityAcc = r.byCityDN[ci].reduce((s, a) => sum(s, a))
    if (!cityAcc.orders) return
    rows.push({ key: name, city: ci, band: null, a: cityAcc })
    HOUR_BANDS.forEach((b) => { const a = r.byCityBand[ci][b.id]; if (a.orders) rows.push({ key: `${name}|${b.id}`, city: ci, band: b.id, a }) })
  })
  return (
    <section className="card span-12">
      <h2>Breakdown: city → hour band</h2>
      <p className="hint">Table view of the current selection. Click a row to drill into that city or band.</p>
      <div className="tbl-wrap">
        <table className="tbl">
          <thead><tr><th>City</th><th>Hour band</th><th>Orders</th><th>Net GMV</th><th>AOV</th><th>Margin / order</th><th>Total margin</th><th>On-time</th></tr></thead>
          <tbody>
            {rows.map(({ key, city, band, a }) => {
              const cm = per(a, 'cm')
              return (
                <tr key={key} className={band === null ? 'city-row' : ''} onClick={() => onDrill(city, band)} tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter') onDrill(city, band) }}>
                  <td>{band === null ? orders.meta.cities[city] : ''}</td>
                  <td>{band === null ? 'All' : HOUR_BANDS[band].label}</td>
                  <td>{fmtInt(a.orders)}</td>
                  <td>{fmtRsCompact(a.gmv - a.refund)}</td>
                  <td>{fmtRs(per(a, 'gmv'))}</td>
                  <td className={cm < 0 ? 'neg' : ''}>{fmtRsSigned(cm)}</td>
                  <td className={a.cm < 0 ? 'neg' : ''}>{fmtRsCompact(a.cm)}</td>
                  <td>{fmtPct(per(a, 'onTime'))}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
function sum(a: Acc, b: Acc): Acc {
  const out = { ...a }
  for (const k of Object.keys(b) as (keyof Acc)[]) out[k] = a[k] + b[k]
  return out
}
