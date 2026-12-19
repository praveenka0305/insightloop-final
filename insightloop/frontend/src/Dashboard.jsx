import { useEffect, useState } from 'react'
import { getAnalytics } from './api'
import { Spark, TrendChart } from './charts'

const FACE = { Positive: '😊', Negative: '😞', Neutral: '😐' }
const CLS = { Positive: 'pos', Negative: 'neg', Neutral: 'neu' }
const ISSUE_COLORS = ['#1a8f6a', '#f97316', '#5fb67f', '#f4b942', '#b7bfc9']

const change = (n) => (n > 0 ? [`↑ +${n}%`, 'up'] : n < 0 ? [`↓ ${n}%`, 'down'] : ['→ 0%', 'flat'])

export default function Dashboard({ goTo }) {
  const [days, setDays] = useState(30)
  const [a, setA] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setError('')
    getAnalytics(days).then(setA).catch(() => setError('Cannot reach the backend. Start it with: uvicorn main:app --reload'))
  }, [days])

  const header = (
    <section className="title-row">
      <div>
        <h2>Dashboard</h2>
        <p>AI-Powered Customer Feedback &amp; Product Intelligence</p>
      </div>
      <select className="select" value={days} onChange={(e) => setDays(Number(e.target.value))}>
        <option value={7}>Last 7 Days</option>
        <option value={30}>Last 30 Days</option>
        <option value={60}>Last 60 Days</option>
      </select>
    </section>
  )

  if (error) return <>{header}<div className="card notice">{error}</div></>
  if (!a) return <>{header}<div className="card notice">Loading…</div></>

  const T = a.trend
  const stats = [
    { l: 'Total Feedback', v: a.total, ch: change(a.total_change), i: '💬', k: 'g', col: '#1a8f6a', sp: T.map((t) => t.count) },
    { l: 'Positive', v: a.positive + '%', ch: change(a.positive_change), i: '😊', k: 'g', col: '#1a8f6a', sp: T.map((t) => t.positive) },
    { l: 'Negative', v: a.negative + '%', ch: change(a.negative_change), i: '😞', k: 'o', col: '#f97316', sp: T.map((t) => t.negative) },
    { l: 'Neutral', v: a.neutral + '%', ch: change(a.neutral_change), i: '😐', k: 'y', col: '#f4b942', sp: T.map((t) => t.neutral) },
  ]
  const top = a.issues[0]
  const maxPct = top ? top.percent || 1 : 1

  let acc = 0
  const stops = a.recurring.map((r, i) => {
    const s = `${ISSUE_COLORS[i]} ${acc}% ${acc + r.percent}%`
    acc += r.percent
    return s
  })
  const donutBg = stops.length ? `conic-gradient(${stops.join(',')})` : '#e4e9e7'

  return (
    <>
      {header}

      <section className="stats">
        {stats.map((s) => (
          <article className="card stat" key={s.l}>
            <div className={`ico ${s.k}`}>{s.i}</div>
            <div><small>{s.l}</small><strong>{s.v}</strong><em className={s.ch[1]}>{s.ch[0]}</em></div>
            <Spark color={s.col} values={s.sp} />
          </article>
        ))}
      </section>

      <section className="row2">
        <article className="card trends">
          <div className="card-head">
            <h3>📈 Sentiment Trends</h3>
            <div className="legend">
              <span><i style={{ background: '#1a8f6a' }} />Positive</span>
              <span><i style={{ background: '#f97316' }} />Negative</span>
              <span><i style={{ background: '#f4b942' }} />Neutral</span>
            </div>
          </div>
          <TrendChart
            labels={T.map((t) => t.label)}
            series={[
              { c: '#1a8f6a', v: T.map((t) => t.positive) },
              { c: '#f97316', v: T.map((t) => t.negative) },
              { c: '#f4b942', v: T.map((t) => t.neutral) },
            ]}
          />
        </article>

        <article className="card issues">
          <div className="card-head"><h3>⚠️ Top Issues</h3><a href="#" onClick={(e) => { e.preventDefault(); goTo('Feedback') }}>View All →</a></div>
          <ul className="bars">
            {a.issues.length === 0 && <li>No issues found</li>}
            {a.issues.map((it, i) => (
              <li key={it.name}>
                <span>{it.name}</span>
                <div><b style={{ width: `${(it.percent / maxPct) * 100}%`, background: ISSUE_COLORS[i] }} /></div>
                <em>{it.percent}%</em>
              </li>
            ))}
          </ul>
        </article>

        <article className="card ai">
          <h3>💡 AI Product Insights</h3>
          <p>{a.insight}</p>
          <div className="robot">🤖</div>
          <button onClick={() => goTo('Reports')}>View Detailed Report →</button>
        </article>
      </section>

      <section className="row3">
        <article className="card recent">
          <div className="card-head"><h3>💬 Recent Feedback</h3><a href="#" onClick={(e) => { e.preventDefault(); goTo('Feedback') }}>View All →</a></div>
          <table>
            <thead><tr><th>Customer</th><th>Product</th><th>Feedback</th><th>Sentiment</th><th>Date</th></tr></thead>
            <tbody>
              {a.recent.map((r) => (
                <tr key={r.id}>
                  <td>{r.customer}</td><td>{r.product}</td><td>{r.text.length > 28 ? r.text.slice(0, 28) + '…' : r.text}</td>
                  <td className={CLS[r.sentiment]}>{FACE[r.sentiment]} {r.sentiment}</td><td>{r.date}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </article>

        <article className="card recurring">
          <div className="card-head"><h3>🔄 Recurring Issues</h3></div>
          <div className="donut-wrap">
            <div className="donut" style={{ background: donutBg }}>
              <div><strong>{top ? top.percent : 0}%</strong><small>{top ? top.name : 'No issues'}</small></div>
            </div>
            <ul className="dl">
              {a.recurring.map((r, i) => (
                <li key={r.name}><i style={{ background: ISSUE_COLORS[i] }} />{r.name}<em>{r.percent}%</em></li>
              ))}
            </ul>
          </div>
        </article>

        <article className="card takeaways">
          <h3>✅ Key Takeaways</h3>
          <ul>
            <li><span>✓</span>Customer satisfaction is at {a.positive}%</li>
            <li><span>✓</span>{top ? `${top.name} are the top concern (${top.percent}%)` : 'No major concerns right now'}</li>
            <li><span>✓</span>{a.human_review.pending} feedback items are waiting for human review</li>
          </ul>
        </article>
      </section>
    </>
  )
}
