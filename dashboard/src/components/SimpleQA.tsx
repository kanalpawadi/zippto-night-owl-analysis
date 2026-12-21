import { useState } from 'react'
import { ChevronDownIcon } from './Icons'

type Topic = 'All' | 'Money' | 'Orders' | 'Cities' | 'Test & Data'

interface QA {
  id: number
  topic: Exclude<Topic, 'All'>
  question: string
  shortAnswer: string
  detail: string
}

const ITEMS: QA[] = [
  {
    id: 1,
    topic: 'Orders',
    question: 'How many real delivered orders are in the data?',
    shortAnswer: '316,981 orders',
    detail: 'Across all 16 weeks (3 Aug to 22 Nov 2026) after removing duplicates, test orders and cancelled orders. Refunds are separate negative rows, netted against their original order, so refunded orders still count as delivered.',
  },
  {
    id: 2,
    topic: 'Cities',
    question: 'Which city made the most sales since launch?',
    shortAnswer: 'Bengaluru (₹3.21 Cr)',
    detail: 'Ranked after refunds: 1. Bengaluru ₹3.21 Cr, 2. Mumbai ₹2.92 Cr, 3. Gurugram ₹1.70 Cr, 4. Hyderabad ₹1.68 Cr.',
  },
  {
    id: 3,
    topic: 'Orders',
    question: 'How many orders happen late at night (12–4 am)?',
    shortAnswer: '16.9% of all orders',
    detail: 'Out of 173,726 delivered orders since night delivery launched, 29,343 were placed between midnight and 4 am.',
  },
  {
    id: 4,
    topic: 'Money',
    question: 'Are night shopping baskets smaller than daytime ones?',
    shortAnswer: 'Yes — ₹100 smaller',
    detail: 'A typical night order is ₹475.08 before refunds. A typical daytime order is ₹575.30.',
  },
  {
    id: 5,
    topic: 'Orders',
    question: 'Are night deliveries on time?',
    shortAnswer: 'More often on time (80.3% vs 66.6%)',
    detail: 'But night orders are not faster: they take 12.5 minutes on average vs 9.1 in the day. They hit their promise more often because the night promise is 15 minutes, not 10.',
  },
  {
    id: 6,
    topic: 'Money',
    question: 'Do night orders make or lose money?',
    shortAnswer: 'They lose ₹21.52 each',
    detail: 'Each night order earns ₹48.71 before store costs, but keeping the store open costs ₹70.23 per order. Day orders earn ₹97.17 each.',
  },
  {
    id: 7,
    topic: 'Cities',
    question: 'Which city loses the most on every night order?',
    shortAnswer: 'Hyderabad (−₹52.14 each)',
    detail: 'Gurugram is close behind (−₹50.65). Both get about half as many night orders per store as Bengaluru (−₹1.77), so each order carries double the store cost.',
  },
  {
    id: 8,
    topic: 'Orders',
    question: 'Do people who order at night come back again?',
    shortAnswer: 'Yes — 85.7% order 2+ times',
    detail: '7,687 out of 8,968 night shoppers placed two or more night orders during the 8 weeks after launch.',
  },
  {
    id: 9,
    topic: 'Money',
    question: 'Are refunds higher at night or during the day?',
    shortAnswer: 'Higher at night (2.72% vs 1.81%)',
    detail: 'Still small overall, and even counting refunds as full lost sales does not change the main answer: night orders still lose money.',
  },
  {
    id: 10,
    topic: 'Test & Data',
    question: 'How many duplicate orders did we clean out?',
    shortAnswer: '3,702 duplicates removed',
    detail: 'Some orders appeared twice — once from the app and once from an older system. We kept one clean copy per order.',
  },
  {
    id: 11,
    topic: 'Test & Data',
    question: 'How many rows had the wrong time zone (UTC)?',
    shortAnswer: '102,224 rows fixed',
    detail: 'We shifted UTC times forward by 5 hours 30 minutes to India time (IST) so morning orders were not wrongly counted as midnight orders.',
  },
  {
    id: 12,
    topic: 'Test & Data',
    question: 'Did free night delivery really increase orders?',
    shortAnswer: '+14.9% at first, then faded',
    detail: 'Free delivery averaged 0.75 night orders per user vs 0.65 when paying ₹25. The jump was huge in week 1 (+37%) and almost zero by week 8.',
  },
]

const TOPICS: Topic[] = ['All', 'Money', 'Orders', 'Cities', 'Test & Data']

export function SimpleQA() {
  const [topic, setTopic] = useState<Topic>('All')
  const [openId, setOpenId] = useState<number | null>(6)

  const shown = topic === 'All' ? ITEMS : ITEMS.filter((i) => i.topic === topic)

  return (
    <section className="card span-12" id="answers">
      <div className="card-head">
        <div>
          <h2>12 quick answers in plain English</h2>
          <p className="hint">Click any question to see the simple explanation behind the number.</p>
        </div>
        <div className="qa-topics" role="tablist" aria-label="Filter questions by topic">
          {TOPICS.map((t) => (
            <button key={t} className="chip" role="tab" aria-pressed={topic === t} onClick={() => setTopic(t)}>
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="qa-grid">
        {shown.map((item) => {
          const isOpen = openId === item.id
          return (
            <div className={`qa-item ${isOpen ? 'open' : ''}`} key={item.id}>
              <button
                className="qa-trigger"
                aria-expanded={isOpen}
                onClick={() => setOpenId(isOpen ? null : item.id)}
              >
                <span className="qa-num">{item.id}</span>
                <span className="qa-q">{item.question}</span>
                <span className="qa-ans-pill">{item.shortAnswer}</span>
                <ChevronDownIcon size={17} open={isOpen} />
              </button>
              {isOpen && <div className="qa-body">{item.detail}</div>}
            </div>
          )
        })}
      </div>
    </section>
  )
}
