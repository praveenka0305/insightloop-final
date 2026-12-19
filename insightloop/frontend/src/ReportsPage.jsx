import { getFeedback } from './api'

export default function ReportsPage() {
  const exportCsv = async () => {
    const rows = await getFeedback('', '')
    const head = ['id', 'customer', 'product', 'feedback', 'category', 'sentiment', 'emotion', 'status', 'created_at']
    const esc = (v) => `"${String(v).replace(/"/g, '""')}"`
    const lines = rows.map((r) => [r.id, r.customer, r.product, r.text, r.category, r.sentiment, r.emotion, r.review_status, r.created_at].map(esc).join(','))
    const blob = new Blob([[head.join(','), ...lines].join('\n')], { type: 'text/csv' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'insightloop-feedback.csv'
    a.click()
  }
  return (
    <>
      <section className="title-row"><div><h2>Reports</h2><p>Export your feedback data</p></div></section>
      <article className="card notice">
        <p>Download all feedback with AI sentiment, category and review status.</p>
        <button className="btn" onClick={exportCsv}>Export CSV</button>
      </article>
    </>
  )
}
