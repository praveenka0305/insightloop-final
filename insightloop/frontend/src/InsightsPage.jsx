import { useEffect, useState } from 'react'
import { getInsights } from './api'

const TREND = { rising: '📈 Rising', falling: '📉 Falling', stable: '➡️ Stable' }

export default function InsightsPage() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    getInsights().then(setD).catch(() => setErr('Cannot reach the backend. Start it with: uvicorn main:app --reload'))
  }, [])

  return (
    <>
      <section className="title-row"><div><h2>AI Insights</h2><p>What customers are telling you and what to fix first</p></div></section>
      {err && <div className="card notice">{err}</div>}
      {!d && !err && <div className="card notice">Loading…</div>}
      {d && (
        <>
          <article className="card ai insight-banner"><h3>💡 Summary</h3><p>{d.summary}</p></article>

          {d.emerging.length > 0 && (
            <article className="card alert">
              <h3>🚨 Emerging Issues</h3>
              <ul>
                {d.emerging.map((e) => (
                  <li key={e.category}><b>{e.category}</b>: {e.this_week} negative reports this week vs {e.weekly_average} per week before</li>
                ))}
              </ul>
            </article>
          )}

          <section className="grid2">
            {d.issues.map((i) => (
              <article className="card issue-card" key={i.category}>
                <div className="card-head">
                  <h3>{i.category}</h3>
                  <span className={`prio ${i.priority.toLowerCase()}`}>{i.priority} priority</span>
                </div>
                <p className="meta">{i.count} negative · {i.share}% of issues · {TREND[i.trend]} (was {i.previous_count})</p>
                <p className="reco">✅ {i.recommendation}</p>
                {i.examples.length > 0 && (
                  <ul className="examples">{i.examples.map((t, k) => <li key={k}>“{t}”</li>)}</ul>
                )}
              </article>
            ))}
            {d.issues.length === 0 && <article className="card notice">No negative feedback found.</article>}
          </section>
        </>
      )}
    </>
  )
}
