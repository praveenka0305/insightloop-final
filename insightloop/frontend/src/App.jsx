import { useEffect, useRef, useState } from 'react'
import './index.css'
import './Dashboard.css'
import { clearToken, getToken, me } from './api'
import LoginPage from './LoginPage'
import Topbar from './Topbar'
import Dashboard from './Dashboard'
import FeedbackPage from './FeedbackPage'
import ReportsPage from './ReportsPage'
import AnalyticsPage from './AnalyticsPage'
import InsightsPage from './InsightsPage'
import SettingsPage from './SettingsPage'

const NAV = [
  ['🏠', 'Dashboard'], ['💬', 'Feedback'], ['📊', 'Analytics'], ['⚙️', 'AI Insights'],
  ['🧑‍💼', 'Human Review'], ['📄', 'Reports'], ['🛠️', 'Settings'],
]

export default function App() {
  const [authed, setAuthed] = useState(!!getToken())
  const [user, setUser] = useState(null)
  const [page, setPage] = useState('Dashboard')
  const [query, setQuery] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const content = useRef(null)

  const logout = () => { clearToken(); setUser(null); setAuthed(false); setPage('Dashboard'); setQuery('') }

  // api.js fires this event when the server says the session is invalid or expired
  useEffect(() => {
    window.addEventListener('il-logout', logout)
    return () => window.removeEventListener('il-logout', logout)
  }, [])

  useEffect(() => { if (authed) me().then(setUser).catch(() => {}) }, [authed])

  // jump back to the top when the page changes
  useEffect(() => { content.current?.scrollTo(0, 0) }, [page])

  if (!authed) return <LoginPage onLoggedIn={(u) => { setUser(u); setAuthed(true) }} />

  const onSearch = (v) => { setQuery(v); if (v && page !== 'Feedback') setPage('Feedback') }

  let view
  if (page === 'Dashboard') view = <Dashboard goTo={setPage} />
  else if (page === 'Feedback') view = <FeedbackPage query={query} />
  else if (page === 'Human Review') view = <FeedbackPage query={query} onlyPending />
  else if (page === 'Reports') view = <ReportsPage />
  else if (page === 'Analytics') view = <AnalyticsPage />
  else if (page === 'AI Insights') view = <InsightsPage />
  else view = <SettingsPage user={user} onUserChange={setUser} onLogout={logout} />

  return (
    <div className={`app ${menuOpen ? 'menu-open' : ''}`}>
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">∞</div>
          <h1>InsightLoop</h1>
          <p>Turn Feedback into<br />Product Growth</p>
        </div>
        <nav>
          {NAV.map(([ic, name]) => (
            <a key={name} href="#" className={page === name ? 'active' : ''}
               onClick={(e) => { e.preventDefault(); setPage(name); setMenuOpen(false) }}>
              <span>{ic}</span>{name}
            </a>
          ))}
        </nav>
        <div className="promo"><div className="rocket">🚀</div><p>Smarter Insights.<br />Better Products.</p></div>
      </aside>

      <div className="backdrop" onClick={() => setMenuOpen(false)} />

      <main>
        <Topbar query={query} onSearch={onSearch} user={user} goTo={setPage} onLogout={logout} onMenu={() => setMenuOpen(true)} />
        <div className="content" ref={content}>{view}</div>
      </main>
    </div>
  )
}
