import { useEffect, useState } from 'react'
import { API, clearData, loadDemo, ping, updateMe } from './api'

export default function SettingsPage({ user, onUserChange, onLogout }) {
  const [name, setName] = useState(user?.name || '')
  const [online, setOnline] = useState(null)
  const [msg, setMsg] = useState('')

  useEffect(() => { setName(user?.name || '') }, [user])
  useEffect(() => { ping().then(() => setOnline(true)).catch(() => setOnline(false)) }, [])

  const save = async (e) => {
    e.preventDefault()
    try { onUserChange(await updateMe(name)); setMsg('Name saved.') } catch (err) { setMsg(err.message) }
  }
  const wipe = async () => {
    if (!window.confirm('Delete ALL feedback? This cannot be undone.')) return
    try { await clearData(); setMsg('All feedback deleted.') } catch { setMsg('Backend is offline.') }
  }
  const demo = async () => {
    try { await loadDemo(); setMsg('300 demo feedbacks added.') } catch { setMsg('Backend is offline.') }
  }

  return (
    <>
      <section className="title-row"><div><h2>Settings</h2><p>Profile, connection and data management</p></div></section>
      {msg && <div className="card notice">{msg}</div>}

      <article className="card set-card">
        <h3>Profile</h3>
        <p>Email: <b>{user?.email || '…'}</b></p>
        <form onSubmit={save} className="set-row">
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Display name" />
          <button className="btn" type="submit">Save</button>
        </form>
      </article>

      <article className="card set-card">
        <h3>Backend connection</h3>
        <p>API address: <code>{API}</code></p>
        <p>Status: {online === null ? 'Checking…' : online ? <b className="pos">● Connected</b> : <b className="neg">● Offline</b>}</p>
      </article>

      <article className="card set-card">
        <h3>Data</h3>
        <div className="set-row">
          <button className="btn" onClick={demo}>Add 300 demo feedbacks</button>
          <button className="btn danger" onClick={wipe}>Delete all feedback</button>
        </div>
      </article>

      <article className="card set-card">
        <h3>Account</h3>
        <div className="set-row"><button className="btn danger" onClick={onLogout}>Log out</button></div>
      </article>
    </>
  )
}
