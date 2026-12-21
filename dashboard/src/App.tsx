import { useEffect, useMemo, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import {
  aggregate, fmtInt, fmtPct, fmtRs, fmtRsCompact, fmtRsSigned, LAUNCH_WEEK, lift, loadOrders, per,
  weekLabel, type Acc, type Filters, type Orders, type Result,
} from './data'
import {
  AlertIcon, ChartIcon, CheckCircleIcon, ChevronDownIcon, MoonIcon, ResetIcon, SlidersIcon, SunIcon,
} from './components/Icons'
import { Simulator } from './components/Simulator'
import { SimpleQA } from './components/SimpleQA'

const C = {
  night: 'var(--series-1)', day: 'var(--series-2)', control: 'var(--series-3)', free: 'var(--series-4)',
  grid: 'var(--grid)', axis: 'var(--axis)', ref: 'var(--ref)', pos: 'var(--div-pos)', neg: 'var(--div-neg)',
}

const SIMPLE_BANDS = [
  { id: 0, label: 'Night (12–4 am)' },
  { id: 1, label: 'Morning (4–10 am)' },
  { id: 2, label: 'Midday (10 am–4 pm)' },
  { id: 3, label: 'Evening (4–10 pm)' },
  { id: 4, label: 'Late (10 pm–12 am)' },
]

const ALL: Filters = { weekFrom: 1, weekTo: 16, cities: [], bands: [], group: -1, hour: null }
const SINCE_LAUNCH: Filters = { ...ALL, weekFrom: LAUNCH_WEEK }
const tick = { fill: 'var(--text-secondary)', fontSize: 12 }
const rsAxis = (x: number) => `${x < 0 ? '−' : ''}₹${Math.abs(x)}`
const range = (a: number, b: number) => Array.from({ length: b - a + 1 }, (_, i) => a + i)

type ViewTab = 'all' | 'story' | 'money' | 'planner' | 'test' | 'answers'
const VIEW_TABS: { id: ViewTab; label: string }[] = [
  { id: 'all', label: 'All sections' },
  { id: 'story', label: 'Big picture' },
  { id: 'money', label: 'Where money goes' },
  { id: 'planner', label: 'What if planner' },
  { id: 'test', label: 'Free delivery test' },
  { id: 'answers', label: '12 quick answers' },
]

type MetricKey = 'cm' | 'orders' | 'gmv' | 'aov' | 'ontime'
const METRICS: Record<MetricKey, { label: string; of: (a: Acc) => number; fmt: (x: number) => string; axis: (x: number) => string }> = {
  cm: { label: 'Profit or loss per order', of: (a) => per(a, 'cm'), fmt: fmtRsSigned, axis: rsAxis },
  orders: { label: 'Number of orders', of: (a) => a.orders, fmt: fmtInt, axis: (x) => (x >= 1000 ? `${x / 1000}K` : `${x}`) },
  gmv: { label: 'Total sales (after refunds)', of: (a) => a.gmv - a.refund, fmt: fmtRsCompact, axis: (x) => fmtRsCompact(x) },
  aov: { label: 'Typical order size', of: (a) => per(a, 'gmv'), fmt: fmtRs, axis: (x) => `₹${x}` },
  ontime: { label: 'On-time deliveries', of: (a) => per(a, 'onTime'), fmt: (x) => fmtPct(x), axis: (x) => `${Math.round(x * 100)}%` },
}

export default function App() {
  const [orders, setOrders] = useState<Orders | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [f, setF] = useState<Filters>(SINCE_LAUNCH)
  const [tab, setTab] = useState<ViewTab>('all')
  const [theme, setTheme] = useState<'light' | 'dark' | null>(null)

  useEffect(() => { loadOrders().then(setOrders).catch((e) => setError(String(e))) }, [])
  useEffect(() => { if (theme) document.documentElement.dataset.theme = theme }, [theme])
  const r = useMemo(() => (orders ? aggregate(orders, f) : null), [orders, f])

  if (error) return <div className="loading">Could not load the data: {error}</div>
  if (!orders || !r) return <div className="loading">Loading 316,981 real delivered orders…</div>

  const set = (patch: Partial<Filters>) => setF((p) => ({ ...p, ...patch }))
  const toggle = (arr: number[], v: number) => (arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v].sort())
  const isDark = theme ? theme === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches

  const night = r.byDN[1]
  const nightCm = per(night, 'cm')
  const scopeLabel = f.cities.length ? f.cities.map((i) => orders.meta.cities[i]).join(', ') : 'all 4 cities'
  const show = (section: ViewTab) => tab === 'all' || tab === section

  const jumpTo = (target: ViewTab, elId: string) => {
    if (tab !== 'all') setTab(target)
    setTimeout(() => document.getElementById(elId)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 40)
  }

  return (
    <div className="app">
      {/* ------------------------------------------------------------ Hero Banner */}
      <header className="hero">
        <img
          src={`${import.meta.env.BASE_URL}images/hero-night-rider.jpg`}
          alt="AI illustration of a friendly late-night delivery rider on an electric scooter along a glowing city street"
          className="hero-bg"
        />
        <div className="hero-scrim" aria-hidden="true" />
        <button className="hero-theme" onClick={() => setTheme(isDark ? 'light' : 'dark')} aria-label="Switch color theme">
          {isDark ? <SunIcon size={15} /> : <MoonIcon size={15} />}
          {isDark ? 'Light mode' : 'Dark mode'}
        </button>
        <div className="hero-spacer" />
        <div className="hero-content">
          <div className="hero-pill">
            <span className="hero-dot" />
            Zippto Night Owl · 316,981 real orders
          </div>
          <h1>Are late-night orders making money?</h1>
          {night.orders > 0 ? (
            <div className={`hero-answer ${nightCm < 0 ? 'loss' : 'profit'}`}>
              {nightCm < 0 ? <AlertIcon size={18} /> : <CheckCircleIcon size={18} />}
              {nightCm < 0
                ? `Not yet — each night order loses ${fmtRs(-nightCm)}.`
                : `Yes — each night order earns ${fmtRs(nightCm)}.`}
            </div>
          ) : (
            <div className="hero-answer neutral">No night orders in this filter selection.</div>
          )}
          <p>
            Night deliveries (12–4 am) usually arrive within their promised time and shoppers come back often. They lose money only
            because too few orders share the <b>₹2,300</b> cost to keep each store open at night.
          </p>
          <div className="hero-actions">
            <button className="btn-primary" onClick={() => jumpTo('planner', 'simulator')}>
              <SlidersIcon size={16} /> Try "What if" planner
            </button>
            <button className="btn-ghost" onClick={() => jumpTo('money', 'money-charts')}>
              <ChartIcon size={16} /> Explore charts
            </button>
          </div>
        </div>
      </header>

      {/* ------------------------------------------------------------ Section Tabs */}
      <nav className="view-tabs" aria-label="Choose a section">
        {VIEW_TABS.map((t) => (
          <button
            key={t.id}
            className={`tab-btn ${tab === t.id ? 'active' : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {/* ------------------------------------------------------------ Filter Bar */}
      <div className="filters" role="toolbar" aria-label="Filter orders">
        <div className="fgroup">
          <span className="flabel">When</span>
          <button className="chip" aria-pressed={f.weekFrom === 9 && f.weekTo === 16} onClick={() => set({ weekFrom: 9, weekTo: 16 })}>
            Since launch
          </button>
          <button className="chip" aria-pressed={f.weekFrom === 1 && f.weekTo === 8} onClick={() => set({ weekFrom: 1, weekTo: 8 })}>
            Before launch
          </button>
          <button className="chip" aria-pressed={f.weekFrom === 1 && f.weekTo === 16} onClick={() => set({ weekFrom: 1, weekTo: 16 })}>
            All 16 weeks
          </button>
          <select className="sel" aria-label="Start week" value={f.weekFrom} onChange={(e) => set({ weekFrom: +e.target.value, weekTo: Math.max(+e.target.value, f.weekTo) })}>
            {range(1, 16).map((w) => <option key={w} value={w}>{weekLabel(w)}</option>)}
          </select>
          <select className="sel" aria-label="End week" value={f.weekTo} onChange={(e) => set({ weekTo: +e.target.value, weekFrom: Math.min(+e.target.value, f.weekFrom) })}>
            {range(1, 16).map((w) => <option key={w} value={w}>{weekLabel(w)}</option>)}
          </select>
        </div>

        <div className="fgroup">
          <span className="flabel">City</span>
          {orders.meta.cities.map((c, i) => (
            <button key={c} className="chip" aria-pressed={f.cities.includes(i)} onClick={() => set({ cities: toggle(f.cities, i) })}>
              {c}
            </button>
          ))}
        </div>

        <div className="fgroup">
          <span className="flabel">Time</span>
          {SIMPLE_BANDS.map((b) => (
            <button key={b.id} className="chip" aria-pressed={f.bands.includes(b.id)} onClick={() => set({ bands: toggle(f.bands, b.id), hour: null })}>
              {b.label}
            </button>
          ))}
        </div>

        <div className="fgroup">
          <span className="flabel">Fee</span>
          <select className="sel" aria-label="Delivery fee group" value={f.group} onChange={(e) => set({ group: +e.target.value as Filters['group'] })}>
            <option value={-1}>Everyone</option>
            <option value={1}>Free delivery (₹0)</option>
            <option value={0}>Paid ₹25 fee</option>
          </select>
        </div>

        <button className="linkbtn" onClick={() => setF(SINCE_LAUNCH)}>
          <ResetIcon size={14} /> Reset
        </button>
      </div>

      <Crumbs f={f} orders={orders} set={set} />

      {/* ------------------------------------------------------------ Big Picture */}
      {show('story') && (
        <>
          <DayNightStory r={r} />
          <Tiles r={r} />
        </>
      )}

      <div className="grid">
        {/* ------------------------------------------------------------ Where Money Goes */}
        {show('money') && (
          <>
            <div className="span-12" id="money-charts" style={{ height: 0, margin: '-8px 0' }} />
            <WaterfallCard r={r} />
            <TrendCard r={r} f={f} onWeek={(w) => set({ weekFrom: w, weekTo: w })} />
            <HourCard r={r} f={f} onHour={(h) => set({ hour: f.hour === h ? null : h })} />
            <CityCard r={r} orders={orders} onCity={(i) => set({ cities: f.cities.length === 1 && f.cities[0] === i ? [] : [i] })} />
          </>
        )}

        {/* ------------------------------------------------------------ What If Simulator */}
        {show('planner') && (
          <Simulator night={r.byDN[1]} meta={orders.meta} scopeLabel={scopeLabel} />
        )}

        {/* ------------------------------------------------------------ Free Delivery Test */}
        {show('test') && <ExperimentCard r={r} f={f} />}

        {/* ------------------------------------------------------------ 12 Quick Answers & Table */}
        {show('answers') && (
          <>
            <SimpleQA />
            <BreakdownCard
              r={r}
              orders={orders}
              onDrill={(city, band) => set({ cities: [city], bands: band === null ? [] : [band], hour: null })}
            />
          </>
        )}
      </div>

      <footer>
        <b>About this data:</b> Real Zippto Night Owl dataset (3 Aug – 22 Nov 2026), cleaned by <code>sql/01_clean.sql</code> to remove
        3,702 duplicates, 900 test orders, and 8,661 cancelled orders, and fix 102,224 timestamps from UTC to India time (IST).
        Every chart and filter runs live on all 316,981 delivered orders in your browser. Total night store cost over this dataset:{' '}
        {fmtRs(orders.meta.night_store_cost_total)} ({fmtInt(orders.meta.store_nights)} store-nights).
      </footer>
    </div>
  )
}

// ------------------------------------------------------------------ Day vs Night visual story cards
function DayNightStory({ r }: { r: Result }) {
  const [day, night] = r.byDN
  const nightCm = per(night, 'cm')
  const dayCm = per(day, 'cm')
  const beforeStore = night.orders ? nightCm + per(night, 'store') : 0

  return (
    <div className="compare-grid">
      <article className="story-card">
        <div className="story-img-wrap">
          <img
            src={`${import.meta.env.BASE_URL}images/night-store.jpg`}
            alt="AI illustration of a neighborhood grocery store open late at night"
            className="story-img"
          />
          <span className="story-badge night">Night · 12–4 am</span>
        </div>
        <div className="story-body">
          <div className="story-kicker">Profit or loss per night order</div>
          {night.orders ? (
            <>
              <div className={`story-headline ${nightCm < 0 ? 'neg' : 'pos'}`}>
                {fmtRsSigned(nightCm)} <span>each order</span>
              </div>
              <div className="story-stats">
                <span>Typical bill <b>{fmtRs(per(night, 'gmv'))}</b></span>
                <span>On time <b>{fmtPct(per(night, 'onTime'))}</b></span>
                <span>Orders <b>{fmtInt(night.orders)}</b></span>
              </div>
              <p className="story-takeaway">
                Before store costs, each night order actually earns <b>{fmtRsSigned(beforeStore)}</b>.
                Sharing the ₹2,300 store cost turns it into {nightCm < 0 ? 'a loss' : 'a profit'}.
              </p>
            </>
          ) : (
            <p className="story-takeaway">No night orders match the filters right now. Try selecting weeks 9–16 and Night hours.</p>
          )}
        </div>
      </article>

      <article className="story-card">
        <div className="story-img-wrap">
          <img
            src={`${import.meta.env.BASE_URL}images/day-basket.jpg`}
            alt="AI illustration of a sunny basket filled with fresh groceries"
            className="story-img"
          />
          <span className="story-badge day">Day · 6 am–12 am</span>
        </div>
        <div className="story-body">
          <div className="story-kicker">Profit per daytime order</div>
          {day.orders ? (
            <>
              <div className={`story-headline ${dayCm < 0 ? 'neg' : 'pos'}`}>
                {fmtRsSigned(dayCm)} <span>each order</span>
              </div>
              <div className="story-stats">
                <span>Typical bill <b>{fmtRs(per(day, 'gmv'))}</b></span>
                <span>On time <b>{fmtPct(per(day, 'onTime'))}</b></span>
                <span>Orders <b>{fmtInt(day.orders)}</b></span>
              </div>
              <p className="story-takeaway">
                Daytime orders carry bigger baskets, lower rider pay (₹34–₹42), and no extra night store cost.
              </p>
            </>
          ) : (
            <p className="story-takeaway">No daytime orders match the filters right now.</p>
          )}
        </div>
      </article>
    </div>
  )
}

// ------------------------------------------------------------------ filter chips / breadcrumbs
function Crumbs({ f, orders, set }: { f: Filters; orders: Orders; set: (p: Partial<Filters>) => void }) {
  const items: { label: string; clear: Partial<Filters> }[] = []
  if (!(f.weekFrom === 1 && f.weekTo === 16)) {
    items.push({
      label: f.weekFrom === f.weekTo ? weekLabel(f.weekFrom) : `Weeks ${f.weekFrom}–${f.weekTo}`,
      clear: { weekFrom: 1, weekTo: 16 },
    })
  }
  if (f.cities.length) items.push({ label: f.cities.map((i) => orders.meta.cities[i]).join(', '), clear: { cities: [] } })
  if (f.bands.length) items.push({ label: f.bands.map((b) => SIMPLE_BANDS[b].label).join(', '), clear: { bands: [] } })
  if (f.hour !== null) items.push({ label: `Hour ${String(f.hour).padStart(2, '0')}:00`, clear: { hour: null } })
  if (f.group !== -1) items.push({ label: f.group === 1 ? 'Free delivery (₹0)' : 'Paid ₹25 fee', clear: { group: -1 } })

  return (
    <div className="crumbs" aria-live="polite">
      <span>Showing:</span>
      {items.length ? items.map((it) => (
        <span className="crumb" key={it.label}>
          {it.label}
          <button aria-label={`Remove ${it.label}`} onClick={() => set(it.clear)}>×</button>
        </span>
      )) : <span className="crumb">All orders, all 16 weeks</span>}
    </div>
  )
}

// ------------------------------------------------------------------ stat tiles
function Tiles({ r }: { r: Result }) {
  const [d, n] = r.byDN
  const t = r.total
  const cm = per(t, 'cm')
  return (
    <div className="tiles">
      <Tile label="Orders delivered" value={fmtInt(t.orders)} sub={`${t.orders ? fmtPct(n.orders / t.orders, 1) : '–'} came at night`} />
      <Tile label="Total sales" value={fmtRsCompact(t.gmv - t.refund)} sub={`After refunds (${t.gmv ? fmtPct(t.refund / t.gmv, 2) : '–'})`} />
      <Tile label="Typical order size" value={t.orders ? fmtRs(per(t, 'gmv')) : '–'} sub={`Night ${n.orders ? fmtRs(per(n, 'gmv')) : '–'} · Day ${d.orders ? fmtRs(per(d, 'gmv')) : '–'}`} />
      <Tile label="Profit per order" value={t.orders ? fmtRsSigned(cm) : '–'} valueClass={cm < 0 ? 'neg' : 'pos'}
        sub="Across all selected orders" />
      <Tile label="Repeat night shoppers" value={r.nightCustomers ? fmtPct(r.nightRepeatCustomers / r.nightCustomers, 1) : '–'}
        sub="Ordered 2+ times at night" />
      <Tile label="Arrived on time" value={t.orders ? fmtPct(per(t, 'onTime')) : '–'}
        sub={`Night ${n.orders ? fmtPct(per(n, 'onTime')) : '–'} · Day ${d.orders ? fmtPct(per(d, 'onTime')) : '–'}`} />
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

// ------------------------------------------------------------------ waterfall (plain words!)
function WaterfallCard({ r }: { r: Result }) {
  const [which, setWhich] = useState<0 | 1 | 2>(1)
  const a = which === 2 ? r.total : r.byDN[which]
  const steps = a.orders ? [
    { label: 'Average bill', v: per(a, 'gmv'), kind: 'ref' as const },
    { label: 'Minus discount', v: -per(a, 'discount'), kind: 'ref' as const },
    { label: 'Money kept from items', v: per(a, 'goodsMargin'), kind: 'step' as const },
    { label: '+ Delivery fee', v: per(a, 'fee'), kind: 'step' as const },
    { label: '− Rider pay', v: -per(a, 'rider'), kind: 'step' as const },
    { label: '− Packaging bag', v: -per(a, 'packaging'), kind: 'step' as const },
    { label: '− Store night cost', v: -per(a, 'store'), kind: 'step' as const },
  ] : []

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
          <h2>Where the money goes (1 order)</h2>
          <p className="hint">We keep 22% of the item bill after discounts, then pay costs.</p>
        </div>
        <div className="wf-tabs" role="tablist">
          {(['Day', 'Night', 'All'] as const).map((l, i) => (
            <button key={l} className="chip" role="tab" aria-pressed={which === i} onClick={() => setWhich(i as 0 | 1 | 2)}>{l}</button>
          ))}
        </div>
      </div>
      {!a.orders ? <p className="note">No orders match this selection.</p> : (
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
          <Row label="= Final profit / loss" total value={fmtRsSigned(cm)} valueClass={cm < 0 ? 'neg' : 'pos'}>
            <div className="zero" style={{ left: pct(0) }} />
            <div className="bar" style={{ left: pct(Math.min(0, cm)), width: `calc(${pct(Math.max(0, cm))} - ${pct(Math.min(0, cm))})`, background: 'var(--text-primary)' }} />
          </Row>
        </div>
      )}
      <p className="note">
        {a.orders ? (cm < 0
          ? `Each order loses ${fmtRs(-cm)}. Without the store night cost, it would earn ${fmtRsSigned(cm + per(a, 'store'))}.`
          : `Each order earns ${fmtRs(cm)} after paying all costs.`) : ''}
      </p>
    </section>
  )
}
function Row({ label, value, children, total, valueClass = '' }: { label: string; value: string; children?: React.ReactNode; total?: boolean; valueClass?: string }) {
  return (<>
    <div className={`lbl ${total ? 'total' : ''}`}>{label}</div>
    <div className="track">{children}</div>
    <div className={`val ${valueClass}`} style={total ? { fontWeight: 800 } : undefined}>{value}</div>
  </>)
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
          <h2>Week by week: night vs day</h2>
          <p className="hint">Click any week dot on the chart to zoom into that week.</p>
        </div>
        <select className="sel" aria-label="Choose what to compare" value={m} onChange={(e) => setM(e.target.value as MetricKey)}>
          {Object.entries(METRICS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
      </div>
      <div className="legend">
        <span><i className="key-line" style={{ background: C.night }} />Night (12–4 am)</span>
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
          <Line type="linear" dataKey="Day" stroke={C.day} strokeWidth={2.5} dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: 'var(--surface-1)' }} connectNulls={false} isAnimationActive={false} />
          <Line type="linear" dataKey="Night" stroke={C.night} strokeWidth={2.5} dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface-1)', fill: C.night }} activeDot={{ r: 5, strokeWidth: 2, stroke: 'var(--surface-1)' }} connectNulls={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </section>
  )
}

function SignedBar(props: { x?: number; y?: number; width?: number; height?: number; fill?: string; value?: number | number[]; opacity?: number }) {
  const { x = 0, y = 0, width = 0, fill } = props
  let { height = 0 } = props
  const v = Array.isArray(props.value) ? props.value[1] - props.value[0] : props.value ?? 0
  const top = Math.min(y, y + height)
  height = Math.abs(height)
  if (height < 0.5) return null
  const rr = Math.min(4, height, width / 2)
  const d = v < 0
    ? `M${x},${top} h${width} v${height - rr} q0,${rr} ${-rr},${rr} h${-(width - 2 * rr)} q${-rr},0 ${-rr},${-rr} Z`
    : `M${x},${top + height} v${-(height - rr)} q0,${-rr} ${rr},${-rr} h${width - 2 * rr} q${rr},0 ${rr},${rr} v${height - rr} Z`
  return <path d={d} fill={fill} opacity={props.opacity} />
}

// ------------------------------------------------------------------ by hour
function HourCard({ r, f, onHour }: { r: Result; f: Filters; onHour: (h: number) => void }) {
  const data = range(0, 23).map((h) => ({ hour: h, cm: r.byHour[h].orders ? per(r.byHour[h], 'cm') : null, orders: r.byHour[h].orders, a: r.byHour[h] }))
  return (
    <section className="card span-6">
      <h2>Profit or loss by hour of day</h2>
      <p className="hint">Bars below zero lose money. Click any bar to zoom into that hour. (No orders 4–6 am.)</p>
      <div className="legend">
        <span><i className="key-rect" style={{ background: C.night }} />Night hour (12–4 am)</span>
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
            return <TT title={`${String(p.hour).padStart(2, '0')}:00 – ${String((p.hour + 1) % 24).padStart(2, '0')}:00`} rows={[
              { key: 'Profit / order', color: p.hour < 4 ? C.night : C.day, value: p.cm == null ? '–' : fmtRsSigned(p.cm) },
              { key: 'Orders', color: 'transparent', value: fmtInt(p.orders) },
              { key: 'Rider pay', color: 'transparent', value: p.orders ? fmtRs(per(p.a, 'rider')) : '–' },
              { key: 'Store night cost', color: 'transparent', value: p.orders ? fmtRs(per(p.a, 'store')) : '–' },
            ]} />
          }} />
          <Bar dataKey="cm" maxBarSize={24} isAnimationActive={false}
            shape={(props: unknown) => {
              const p = props as { payload: (typeof data)[number] }
              const sel = f.hour === null || f.hour === p.payload.hour
              return <SignedBar {...(props as object)} fill={p.payload.hour < 4 ? C.night : C.day} opacity={sel ? 1 : 0.3} />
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
    const storeNights = n.orders ? Math.max(1, n.store / 2300) : 0
    const vol = storeNights ? n.orders / storeNights : 0
    const beforeStore = n.orders ? per(n, 'cm') + per(n, 'store') : 0
    const need = beforeStore > 0 ? 2300 / beforeStore : 0
    const gapPct = vol > 0 && need > 0 ? ((need - vol) / vol) * 100 : 0
    return { city: c, i, Day: d.orders ? per(d, 'cm') : null, Night: n.orders ? per(n, 'cm') : null, d, n, vol, need, gapPct }
  })

  return (
    <section className="card span-6">
      <h2>Profit or loss by city</h2>
      <p className="hint">Cities with fewer night orders have to split the ₹2,300 store cost among fewer people. Click a city to focus on it.</p>
      <div className="legend">
        <span><i className="key-rect" style={{ background: C.night }} />Night</span>
        <span><i className="key-rect" style={{ background: C.day }} />Day</span>
      </div>
      <ResponsiveContainer width="100%" height={205}>
        <BarChart data={data} margin={{ top: 10, right: 8, bottom: 0, left: 8 }} barGap={3} barCategoryGap="28%"
          onClick={(s) => { const i = Number(s?.activeTooltipIndex); if (!Number.isNaN(i) && data[i]) onCity(data[i].i) }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="city" tick={tick} stroke={C.axis} tickLine={false} />
          <YAxis tick={tick} tickFormatter={rsAxis} stroke={C.axis} tickLine={false} axisLine={false} width={52} />
          <ReferenceLine y={0} stroke={C.axis} />
          <Tooltip cursor={{ fill: 'var(--wash)' }} content={({ active, payload }) => {
            if (!active || !payload?.length) return null
            const p = payload[0].payload as (typeof data)[number]
            return <TT title={p.city} rows={[
              { key: 'Night profit / order', color: C.night, value: p.Night == null ? '–' : fmtRsSigned(p.Night) },
              { key: 'Day profit / order', color: C.day, value: p.Day == null ? '–' : fmtRsSigned(p.Day) },
              { key: 'Night orders', color: 'transparent', value: fmtInt(p.n.orders) },
              { key: 'Orders / store / night', color: 'transparent', value: p.vol ? p.vol.toFixed(1) : '–' },
            ]} />
          }} />
          <Bar dataKey="Night" fill={C.night} maxBarSize={26} isAnimationActive={false} shape={(p: unknown) => <SignedBar {...(p as object)} fill={C.night} />} />
          <Bar dataKey="Day" fill={C.day} maxBarSize={26} isAnimationActive={false} shape={(p: unknown) => <SignedBar {...(p as object)} fill={C.day} />} />
        </BarChart>
      </ResponsiveContainer>

      <div className="city-pills">
        {data.map((d) => {
          const status = d.gapPct <= 10 ? { cls: 'close', txt: 'Almost even' }
            : d.gapPct <= 40 ? { cls: 'mid', txt: `+${Math.round(d.gapPct)}% more` }
              : { cls: 'far', txt: 'Needs ~2× orders' }
          return (
            <button key={d.city} className="city-pill" onClick={() => onCity(d.i)}>
              <div>
                <b>{d.city}</b>
                <span>{d.n.orders ? `${d.vol.toFixed(1)} orders/night now` : 'No night orders'}</span>
              </div>
              {d.n.orders > 0 && <span className={`status-tag ${status.cls}`}>{status.txt}</span>}
            </button>
          )
        })}
      </div>
    </section>
  )
}

// ------------------------------------------------------------------ free delivery test
function ExperimentCard({ r, f }: { r: Result; f: Filters }) {
  const [showMath, setShowMath] = useState(false)
  const [c, t] = r.exp.groups
  const L = lift(r.exp)
  const weeks = range(Math.max(LAUNCH_WEEK, f.weekFrom), f.weekTo)
  const data = weeks.map((w) => ({
    week: w,
    'Paid ₹25 fee': c.assigned ? c.byWeek[w - 1] / c.assigned : null,
    'Free delivery (₹0)': t.assigned ? t.byWeek[w - 1] / t.assigned : null,
  }))

  return (
    <section className="card span-12" id="experiment">
      <div className="eyebrow">8-week real test · 42,000 shoppers</div>
      <h2>Did free night delivery really work?</h2>
      <p className="hint">
        Half the shoppers got <b>free night delivery (₹0)</b> and the other half paid <b>₹25</b>.
        People ordered more at first, but by week 8 the jump disappeared — and giving up the ₹25 fee lost more money.
      </p>

      {weeks.length === 0 || !L ? (
        <p className="note">Pick weeks from Week 9 onward with Night hours included to see the test results.</p>
      ) : (
        <>
          <div className="exp-stats">
            <div className="exp-box">
              Free delivery (₹0)
              <b>{L.treatment.toFixed(2)} orders</b>
              per shopper ({fmtInt(t.nightOrders)} orders / {fmtInt(t.assigned)} people)
            </div>
            <div className="exp-box">
              Paid ₹25 fee
              <b>{L.control.toFixed(2)} orders</b>
              per shopper ({fmtInt(c.nightOrders)} orders / {fmtInt(c.assigned)} people)
            </div>
            <div className="exp-box">
              Average extra orders
              <b className={L.lift >= 0 ? 'pos' : 'neg'}>{L.lift >= 0 ? '+' : ''}{fmtPct(L.lift, 1)}</b>
              Big jump in week 1, faded by week 8
            </div>
          </div>

          <div className="legend">
            <span><i className="key-line" style={{ background: C.free }} />Free delivery (₹0)</span>
            <span><i className="key-line" style={{ background: C.control }} />Paid ₹25 fee</span>
          </div>

          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 8 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="week" tick={tick} tickFormatter={(w) => `Week ${w}`} stroke={C.axis} tickLine={false} />
              <YAxis tick={tick} tickFormatter={(x) => x.toFixed(2)} stroke={C.axis} tickLine={false} axisLine={false} width={48} domain={[0, 'auto']} />
              <Tooltip cursor={{ stroke: C.axis }} content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null
                const p = payload[0].payload as (typeof data)[number]
                const l = p['Paid ₹25 fee'] ? (p['Free delivery (₹0)']! / p['Paid ₹25 fee'] - 1) : NaN
                return <TT title={weekLabel(Number(label))} rows={[
                  { key: 'Free delivery (₹0)', color: C.free, value: p['Free delivery (₹0)']?.toFixed(3) ?? '–', line: true },
                  { key: 'Paid ₹25 fee', color: C.control, value: p['Paid ₹25 fee']?.toFixed(3) ?? '–', line: true },
                  { key: 'Extra orders', color: 'transparent', value: Number.isFinite(l) ? `${l >= 0 ? '+' : ''}${fmtPct(l)}` : '–' },
                ]} />
              }} />
              <Line type="linear" dataKey="Free delivery (₹0)" stroke={C.free} strokeWidth={2.5} dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface-1)', fill: C.free }} isAnimationActive={false} />
              <Line type="linear" dataKey="Paid ₹25 fee" stroke={C.control} strokeWidth={2.5} dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface-1)', fill: C.control }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>

          <p className="note">
            <b>Plain takeaway:</b> Free delivery mainly got existing night shoppers to order slightly more often for a few weeks.
            Share of shoppers who tried night delivery at least once was nearly the same ({fmtPct(t.converted / t.assigned)} vs {fmtPct(c.converted / c.assigned)}).
          </p>

          <button className="math-toggle" onClick={() => setShowMath((s) => !s)} aria-expanded={showMath}>
            {showMath ? 'Hide math details' : 'Show math details (for analysts)'}
            <ChevronDownIcon size={15} open={showMath} />
          </button>
          {showMath && (
            <div className="math-box">
              Randomised 50/50 intention-to-treat comparison (every assigned user counted, ordering or not).
              Lift: <b>{L.lift >= 0 ? '+' : ''}{fmtPct(L.lift, 2)}</b> · 95% confidence interval: <b>{fmtPct(L.lo, 1)} to {fmtPct(L.hi, 1)}</b> ·
              p-value: <b>{L.p < 0.001 ? '< 0.001' : L.p.toFixed(3)}</b>. (The Fee filter above does not apply to this test card.)
            </div>
          )}
        </>
      )}
    </section>
  )
}

// ------------------------------------------------------------------ breakdown table
function BreakdownCard({ r, orders, onDrill }: { r: Result; orders: Orders; onDrill: (city: number, band: number | null) => void }) {
  const rows: { key: string; city: number; band: number | null; a: Acc }[] = []
  orders.meta.cities.forEach((name, ci) => {
    const cityAcc = r.byCityDN[ci].reduce((s, a) => sum(s, a))
    if (!cityAcc.orders) return
    rows.push({ key: name, city: ci, band: null, a: cityAcc })
    SIMPLE_BANDS.forEach((b) => {
      const a = r.byCityBand[ci][b.id]
      if (a.orders) rows.push({ key: `${name}|${b.id}`, city: ci, band: b.id, a })
    })
  })

  return (
    <section className="card span-12">
      <h2>Full numbers by city and time of day</h2>
      <p className="hint">Click any row to filter the whole page to that city or time slot.</p>
      <div className="tbl-wrap">
        <table className="tbl">
          <thead>
            <tr>
              <th>City</th>
              <th>Time of day</th>
              <th>Orders</th>
              <th>Total sales</th>
              <th>Typical bill</th>
              <th>Profit / order</th>
              <th>Total profit</th>
              <th>On time</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ key, city, band, a }) => {
              const cm = per(a, 'cm')
              return (
                <tr key={key} className={band === null ? 'city-row' : ''} onClick={() => onDrill(city, band)} tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter') onDrill(city, band) }}>
                  <td>{band === null ? orders.meta.cities[city] : ''}</td>
                  <td>{band === null ? 'All day & night' : SIMPLE_BANDS[band].label}</td>
                  <td>{fmtInt(a.orders)}</td>
                  <td>{fmtRsCompact(a.gmv - a.refund)}</td>
                  <td>{fmtRs(per(a, 'gmv'))}</td>
                  <td className={cm < 0 ? 'neg' : 'pos'}>{fmtRsSigned(cm)}</td>
                  <td className={a.cm < 0 ? 'neg' : 'pos'}>{fmtRsCompact(a.cm)}</td>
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
