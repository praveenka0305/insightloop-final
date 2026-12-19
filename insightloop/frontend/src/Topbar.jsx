import { useEffect, useRef, useState } from 'react'
import { getAnalytics, getInsights } from './api'

export default function Topbar({ query, onSearch, user, goTo, onLogout, onMenu }) {
  const [open, setOpen] = useState('') // '' | 'bell' | 'user'
  const [notes, setNotes] = useState([])
  const [read, setRead] = useState(false)
  const box = useRef(null)

  const loadNotes = async () => {
    try {
      const [a, ins] = await Promise.all([getAnalytics(30), getInsights()])
      const n = []
      if (a.human_review.pending > 0)
        n.push({ icon: '🧑‍💼', text: `${a.human_review.pending} feedback items are waiting for human review`, page: 'Human Review' })
      ins.emerging.forEach((e) =>
        n.push({ icon: '🚨', text: `${e.category}: ${e.this_week} negative reports this week`, page: 'AI Insights' }))
      setNotes(n)
      setRead(false)
    } catch { setNotes([]) }
  }

  useEffect(() => { loadNotes() }, [])

  // close the menus when clicking anywhere else
  useEffect(() => {
    const h = (e) => { if (box.current && !box.current.contains(e.target)) setOpen('') }
    document.addEventListener('mousedown', h)
    return () => document.removeEventListener('mousedown', h)
  }, [])

  const toggle = (name) => {
    if (open === name) return setOpen('')
    setOpen(name)
    if (name === 'bell') loadNotes()
  }
  const name = user?.name || 'User'
  const count = read ? 0 : notes.length

  return (
    <header className="topbar">
      <button className="menu-btn" onClick={onMenu} aria-label="Open menu">☰</button>
      <div className="search">
        <span>🔍</span>
        <input type="text" placeholder="Search feedback..." value={query} onChange={(e) => onSearch(e.target.value)} />
      </div>

      <div className="top-right" ref={box}>
        <div className="pop">
          <button className="bell-btn" onClick={() => toggle('bell')} aria-label="Notifications">
            🔔{count > 0 && <b>{count}</b>}
          </button>
          {open === 'bell' && (
            <div className="dd">
              <div className="dd-head">
                <strong>Notifications</strong>
                {notes.length > 0 && <button className="link-btn" onClick={() => setRead(true)}>Mark all read</button>}
              </div>
              {notes.length === 0 && <p className="dd-empty">You're all caught up 🎉</p>}
              {notes.map((n, i) => (
                <button key={i} className="dd-item" onClick={() => { goTo(n.page); setOpen('') }}>
                  <span>{n.icon}</span><em>{n.text}</em>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="pop">
          <button className="user-btn" onClick={() => toggle('user')}>
            <div className="avatar">{name.charAt(0).toUpperCase()}</div>
            <span>Hi, {name.split(' ')[0]}</span><i>⌄</i>
          </button>
          {open === 'user' && (
            <div className="dd">
              <div className="dd-user"><strong>{name}</strong><small>{user?.email}</small></div>
              <button className="dd-item" onClick={() => { goTo('Settings'); setOpen('') }}><span>⚙️</span><em>Settings</em></button>
              <button className="dd-item danger" onClick={onLogout}><span>🚪</span><em>Log out</em></button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
