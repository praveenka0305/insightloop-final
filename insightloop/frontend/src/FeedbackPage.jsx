import { useEffect, useState } from 'react'
import { addFeedback, getFeedback, reviewFeedback, uploadFeedback } from './api'

const FACE = { Positive: '😊', Negative: '😞', Neutral: '😐' }
const CLS = { Positive: 'pos', Negative: 'neg', Neutral: 'neu' }

export default function FeedbackPage({ query, onlyPending }) {
  const [items, setItems] = useState([])
  const [msg, setMsg] = useState('')
  const [form, setForm] = useState({ customer: '', product: 'Website', text: '' })

  const load = () =>
    getFeedback(query, onlyPending ? 'pending' : '')
      .then(setItems)
      .catch(() => setMsg('Cannot reach the backend. Start it with: uvicorn main:app --reload'))

  useEffect(() => { load() }, [query, onlyPending])

  const submit = async (e) => {
    e.preventDefault()
    try {
      const r = await addFeedback(form)
      setMsg(r.duplicate ? 'This feedback already exists.' : `Saved: ${r.sentiment} · ${r.emotion} · ${r.category}`)
      if (!r.duplicate) setForm({ ...form, text: '' })
      load()
    } catch (err) {
      setMsg('Could not save. Enter customer name and feedback.')
    }
  }

  const onFile = async (e) => {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    setMsg(`Uploading ${file.name}…`)
    try {
      const r = await uploadFeedback(file)
      setMsg(`Uploaded ${r.filename}: ${r.added} added, ${r.duplicates_skipped} duplicates skipped · ` +
        `😊 ${r.sentiment.Positive}  😐 ${r.sentiment.Neutral}  😞 ${r.sentiment.Negative}`)
      load()
    } catch (err) {
      setMsg(err.message)
    }
  }

  const review = async (id, s) => { await reviewFeedback(id, s); load() }

  return (
    <>
      <section className="title-row">
        <div>
          <h2>{onlyPending ? 'Human Review' : 'Feedback'}</h2>
          <p>{onlyPending ? 'Confirm or correct the AI sentiment' : 'Collect and manage customer feedback'}</p>
        </div>
      </section>

      {!onlyPending && (
        <form className="card fb-form" onSubmit={submit}>
          <input placeholder="Customer name" value={form.customer} onChange={(e) => setForm({ ...form, customer: e.target.value })} />
          <select value={form.product} onChange={(e) => setForm({ ...form, product: e.target.value })}>
            <option>Website</option><option>Mobile App</option><option>Product</option>
          </select>
          <input className="wide" placeholder="Write the feedback…" value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} />
          <button type="submit" className="btn">Add feedback</button>
        </form>
      )}
      {!onlyPending && (
        <div className="card upload">
          <div>
            <strong>Upload many feedbacks at once</strong>
            <p>PDF, CSV or TXT file. One feedback per line, or: Customer | Product | Feedback</p>
          </div>
          <label className="btn">
            Choose file
            <input type="file" accept=".pdf,.csv,.txt" onChange={onFile} hidden />
          </label>
        </div>
      )}
      {msg && <div className="card notice">{msg}</div>}

      <article className="card table-card">
        <table>
          <thead>
            <tr><th>Customer</th><th>Product</th><th>Feedback</th><th>Category</th><th>Sentiment</th><th>Date</th><th>Review</th></tr>
          </thead>
          <tbody>
            {items.map((r) => (
              <tr key={r.id}>
                <td>{r.customer}</td><td>{r.product}</td><td className="wrap">{r.text}</td><td>{r.category}</td>
                <td className={CLS[r.sentiment]}>{FACE[r.sentiment]} {r.sentiment}</td><td>{r.date}</td>
                <td>
                  <span className="rv">
                    {['Positive', 'Neutral', 'Negative'].map((s) => (
                      <button key={s} title={`Mark ${s}`} onClick={() => review(r.id, s)}>{FACE[s]}</button>
                    ))}
                    {r.review_status === 'Reviewed' && <b className="badge">Reviewed</b>}
                  </span>
                </td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan="7">Nothing to show.</td></tr>}
          </tbody>
        </table>
      </article>
    </>
  )
}
