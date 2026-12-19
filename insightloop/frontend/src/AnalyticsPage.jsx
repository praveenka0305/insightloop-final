import { useEffect, useState } from 'react'
import { getBreakdown } from './api'

const COLORS = { Positive: '#1a8f6a', Neutral: '#f4b942', Negative: '#f97316' }

function Stacked({ rows }) {
  return (
    <ul className="stack-list">
      {rows.map((r) => (
        <li key={r.name}>
          <div className="stack-head"><span>{r.name}</span><em>{r.total}</em></div>
          <div className="stackbar">
            {['Positive', 'Neutral', 'Negative'].map((k) =>
              r[k] ? <b key={k} title={`${k}: ${r[k]}`} style={{ width: `${(r[k] / r.total) * 100}%`, background: COLORS[k] }} /> : null
            )}
          </div>
        </li>
      ))}
    </ul>
  )
}

export default function AnalyticsPage() {
  const [days, setDays] = useState(30)
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')

  useEffect(() => {
    setErr('')
    getBreakdown(days).then(setD).catch(() => setErr('Cannot reach the backend. Start it with: uvicorn main:app --reload'))
  }, [days])

  const header = (
    <section className="title-row">
      <div><h2>Analytics</h2><p>Detailed breakdown of customer feedback</p></div>
      <select className="select" value={days} onChange={(e) => setDays(Number(e.target.value))}>
        <option value={7}>Last 7 Days</option><option value={30}>Last 30 Days</option><option value={60}>Last 60 Days</option>
      </select>
    </section>
  )
  if (err) return <>{header}<div className="card notice">{err}</div></>
  if (!d) return <>{header}<div className="card notice">Loading…</div></>

  const maxDay = Math.max(...d.daily.map((x) => x.total), 1)
  const maxEmo = Math.max(...d.emotions.map((x) => x.count), 1)

  return (
    <>
      {header}
      <div className="legend legend-top">
        {Object.entries(COLORS).map(([k, c]) => <span key={k}><i style={{ background: c }} />{k}</span>)}
      </div>
      <section className="grid2">
        <article className="card"><h3>Sentiment by Product</h3><Stacked rows={d.by_product} /></article>
        <article className="card"><h3>Sentiment by Category</h3><Stacked rows={d.by_category} /></article>
      </section>
      <section className="grid2">
        <article className="card">
          <h3>Feedback per Day (last 14 days)</h3>
          <div className="daily">
            {d.daily.map((x) => (
              <div key={x.day} className="col" title={`${x.day}: ${x.total} total, ${x.negative} negative`}>
                <div className="bar" style={{ height: `${(x.total / maxDay) * 100}%` }}>
                  <span style={{ height: `${x.total ? (x.negative / x.total) * 100 : 0}%` }} />
                </div>
                <small>{x.day.split(' ')[0]}</small>
              </div>
            ))}
          </div>
          <p className="hint">Orange part = negative feedback</p>
        </article>
        <article className="card">
          <h3>Emotions</h3>
          <ul className="bars">
            {d.emotions.map((e) => (
              <li key={e.name}>
                <span>{e.name}</span>
                <div><b style={{ width: `${(e.count / maxEmo) * 100}%`, background: '#5fb67f' }} /></div>
                <em>{e.count}</em>
              </li>
            ))}
          </ul>
        </article>
      </section>
      <article className="card">
        <h3>Human Review</h3>
        <div className="mini-stats">
          <div><strong>{d.review.reviewed}</strong><small>Reviewed</small></div>
          <div><strong>{d.review.pending}</strong><small>Pending</small></div>
          <div><strong>{d.review.ai_accuracy === null ? '–' : d.review.ai_accuracy + '%'}</strong><small>AI sentiment accuracy</small></div>
        </div>
      </article>
    </>
  )
}
