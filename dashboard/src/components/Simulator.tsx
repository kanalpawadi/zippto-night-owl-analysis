import { useEffect, useState } from 'react'
import { fmtInt, fmtRs, fmtRsCompact, fmtRsSigned, per, type Acc, type Meta } from '../data'
import { AlertIcon, CheckCircleIcon, ResetIcon, SlidersIcon } from './Icons'

interface Props {
  night: Acc
  meta: Meta
  scopeLabel: string
}

const STORE_COST_PER_NIGHT = 2300
const FREE_SHARE = 15754 / 29343 // share of night orders from the free-delivery group (since launch)
const FREE_LIFT = 1.1485 // night orders per user, free vs Rs 25 fee (experiment, 8-week average)

export function Simulator({ night, meta, scopeLabel }: Props) {
  const baseOrders = night.orders
  const storeNights = baseOrders > 0 ? Math.max(1, Math.round(night.store / STORE_COST_PER_NIGHT)) : 0
  const baseVol = storeNights > 0 ? baseOrders / storeNights : 32.7
  const baseFee = baseOrders > 0 ? per(night, 'fee') : 11.58
  const baseAov = baseOrders > 0 ? per(night, 'gmv') : 475
  const baseDisc = baseOrders > 0 ? per(night, 'discount') : 10.84
  const baseRider = baseOrders > 0 ? per(night, 'rider') : 58

  // Start from the exact real values (not rounded), so 'Real data today' reproduces the actual loss
  const [vol, setVol] = useState(baseVol)
  const [fee, setFee] = useState(baseFee)
  const [aov, setAov] = useState(baseAov)
  const [rider, setRider] = useState(baseRider)

  // Keep defaults aligned when filters change
  useEffect(() => {
    setVol(baseVol)
    setFee(baseFee)
    setAov(baseAov)
    setRider(baseRider)
  }, [baseVol, baseFee, baseAov, baseRider])

  if (!baseOrders) {
    return (
      <section className="card span-12 sim-card" id="simulator">
        <div className="sim-empty">
          <img src={`${import.meta.env.BASE_URL}images/night-store.jpg`} alt="Neighborhood store open at night" className="sim-thumb" />
          <div>
            <h2>What if planner</h2>
            <p className="plain-lead">Pick a time range that includes <b>Night (12–4 am)</b> and weeks from <b>Week 9 onward</b> to test ways to make late-night delivery profitable.</p>
          </div>
        </div>
      </section>
    )
  }

  const gm = meta.gross_margin_on_goods
  const pack = meta.packaging_cost_per_order
  const goodsMargin = gm * Math.max(0, aov - baseDisc)
  const beforeStore = goodsMargin + fee - rider - pack
  const storePerOrder = STORE_COST_PER_NIGHT / Math.max(1, vol)
  const profitPerOrder = beforeStore - storePerOrder
  const totalOrders = Math.round(vol * storeNights)
  const totalProfit = profitPerOrder * totalOrders
  const currentProfit = night.cm
  const improvement = totalProfit - currentProfit
  const neededOrders = beforeStore > 0 ? STORE_COST_PER_NIGHT / beforeStore : null

  // Meter scale from -₹80 to +₹80 per order
  const meterMin = -80
  const meterMax = 80
  const clamped = Math.max(meterMin, Math.min(meterMax, profitPerOrder))
  const markerPct = ((clamped - meterMin) / (meterMax - meterMin)) * 100
  const isProfit = profitPerOrder >= 0

  const applyPreset = (name: 'today' | 'fee25' | 'moreOrders' | 'combo') => {
    if (name === 'today') {
      setVol(baseVol)
      setFee(baseFee)
      setAov(baseAov)
      setRider(baseRider)
    } else if (name === 'fee25') {
      // The free-delivery test: users with a Rs 0 fee placed 14.9% more night orders than users paying Rs 25.
      // Charging everyone Rs 25 therefore loses that extra volume from the ~54% of night orders that were free.
      setVol(baseVol * (1 - FREE_SHARE + FREE_SHARE / FREE_LIFT))
      setFee(25)
      setAov(baseAov)
      setRider(baseRider)
    } else if (name === 'moreOrders') {
      setVol(Math.min(75, Math.ceil((neededOrders ?? 48) + 1)))
      setFee(baseFee)
      setAov(baseAov)
      setRider(baseRider)
    } else if (name === 'combo') {
      setVol(42)
      setFee(25)
      setAov(530)
      setRider(52)
    }
  }

  return (
    <section className="card span-12 sim-card" id="simulator">
      <div className="sim-top">
        <div className="sim-intro">
          <div className="eyebrow">
            <SlidersIcon size={15} />
            Interactive Profit Planner
          </div>
          <h2>What if we changed night delivery?</h2>
          <p className="plain-lead">
            Move any slider below to see if late-night orders for <b>{scopeLabel}</b> would make or lose money.
          </p>
          <div className="presets" role="group" aria-label="Quick scenarios">
            <button className="chip preset-btn" onClick={() => applyPreset('today')}>
              <ResetIcon size={14} /> Real data today
            </button>
            <button className="chip preset-btn" onClick={() => applyPreset('fee25')}>
              Charge ₹25 fee to all (−7% orders)
            </button>
            <button className="chip preset-btn" onClick={() => applyPreset('moreOrders')}>
              More orders per store
            </button>
            <button className="chip preset-btn accent" onClick={() => applyPreset('combo')}>
              Balanced fix plan
            </button>
          </div>
        </div>
        <div className="sim-art-wrap">
          <img
            src={`${import.meta.env.BASE_URL}images/night-store.jpg`}
            alt="AI illustration of a small glowing neighborhood grocery store open at night with a parked scooter"
            className="sim-art"
          />
          <span className="art-caption">1 store costs ₹2,300 to stay open each night</span>
        </div>
      </div>

      <div className="sim-body">
        <div className="sim-sliders">
          <SliderRow
            label="Orders per store each night"
            helper={`Today: ${baseVol.toFixed(1)} orders across ${fmtInt(storeNights)} store-nights`}
            value={`${vol.toFixed(1)} orders`}
            min={15}
            max={75}
            step={0.5}
            num={vol}
            onChange={setVol}
          />
          <SliderRow
            label="Delivery fee at night"
            helper={`Today: ${fmtRs(baseFee)} average (half pay ₹0, half pay ₹25)`}
            value={fmtRs(fee)}
            min={0}
            max={40}
            step={1}
            num={fee}
            onChange={setFee}
          />
          <SliderRow
            label="Typical order size"
            helper={`Today: ${fmtRs(baseAov)} before refunds (daytime is ₹575)`}
            value={fmtRs(aov)}
            min={400}
            max={750}
            step={5}
            num={aov}
            onChange={setAov}
          />
          <SliderRow
            label="Rider pay per night order"
            helper={`Today: ₹${Math.round(baseRider)} at night (daytime is ₹34)`}
            value={fmtRs(rider)}
            min={34}
            max={58}
            step={1}
            num={rider}
            onChange={setRider}
          />
        </div>

        <div className={`sim-result ${isProfit ? 'is-profit' : 'is-loss'}`}>
          <div className="sim-verdict-badge">
            {isProfit ? <CheckCircleIcon size={18} /> : <AlertIcon size={18} />}
            {isProfit ? 'Making money!' : 'Still losing money'}
          </div>
          <div className="sim-big-num">
            {fmtRsSigned(profitPerOrder)}
            <span>per night order</span>
          </div>
          <p className="sim-explain">
            {isProfit
              ? `Great! With these numbers, night orders earn ${fmtRsCompact(totalProfit)} total over this period.`
              : `Each order still falls short by ${fmtRs(-profitPerOrder)}. That is ${fmtRsCompact(totalProfit)} lost total.`}
          </p>

          <div className="meter-wrap" aria-label="Profit or loss meter">
            <div className="meter-labels">
              <span>−₹80 loss</span>
              <span className="meter-zero-lbl">₹0 break even</span>
              <span>+₹80 profit</span>
            </div>
            <div className="meter-bar">
              <div className="meter-neg" />
              <div className="meter-pos" />
              <div className="meter-mid" />
              <div className="meter-pin" style={{ left: `${markerPct}%` }} />
            </div>
          </div>

          <div className="sim-mini-grid">
            <div className="sim-mini">
              <span>Kept before store cost</span>
              <b className={beforeStore < 0 ? 'neg' : 'pos'}>{fmtRsSigned(beforeStore)}</b>
            </div>
            <div className="sim-mini">
              <span>Store cost per order</span>
              <b>{fmtRs(storePerOrder)}</b>
            </div>
            <div className="sim-mini">
              <span>Orders needed to break even</span>
              <b>{neededOrders ? `${neededOrders.toFixed(1)} / night` : 'Impossible'}</b>
            </div>
            <div className="sim-mini">
              <span>Change vs. real data</span>
              <b className={improvement >= 0 ? 'pos' : 'neg'}>
                {improvement >= 0 ? '+' : ''}
                {fmtRsCompact(improvement)}
              </b>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

function SliderRow({
  label,
  helper,
  value,
  min,
  max,
  step,
  num,
  onChange,
}: {
  label: string
  helper: string
  value: string
  min: number
  max: number
  step: number
  num: number
  onChange: (n: number) => void
}) {
  return (
    <label className="slider-row">
      <div className="slider-head">
        <span className="slider-label">{label}</span>
        <span className="slider-val">{value}</span>
      </div>
      <input
        type="range"
        className="range"
        min={min}
        max={max}
        step={step}
        value={num}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <span className="slider-help">{helper}</span>
    </label>
  )
}
