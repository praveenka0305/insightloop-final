import { useEffect, useRef, useState } from 'react'
import './Login.css'
import * as api from './api'

// six separate boxes for the verification code
function CodeBoxes({ value, onChange, disabled }) {
  const refs = useRef([])
  const digits = Array.from({ length: 6 }, (_, i) => value[i] || '')
  const focus = (i) => refs.current[Math.max(0, Math.min(5, i))]?.focus()

  const onInput = (i, e) => {
    const v = e.target.value.replace(/\D/g, '')
    if (!v) { const d = [...digits]; d[i] = ''; onChange(d.join('')); return }
    const merged = (value.slice(0, i) + v).slice(0, 6) // handles typing and autofill
    onChange(merged)
    focus(merged.length)
  }
  const onKey = (i, e) => { if (e.key === 'Backspace' && !digits[i]) focus(i - 1) }
  const onPaste = (e) => {
    const t = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6)
    if (t) { e.preventDefault(); onChange(t); focus(t.length) }
  }

  return (
    <div className="boxes" onPaste={onPaste}>
      {digits.map((d, i) => (
        <input key={i} ref={(el) => (refs.current[i] = el)} value={d} disabled={disabled}
          inputMode="numeric" maxLength={6} autoComplete={i === 0 ? 'one-time-code' : 'off'}
          aria-label={`Digit ${i + 1}`} onChange={(e) => onInput(i, e)}
          onKeyDown={(e) => onKey(i, e)} onFocus={(e) => e.target.select()} />
      ))}
    </div>
  )
}

export default function LoginPage({ onLoggedIn }) {
  // modes: code (email code) | password | forgot (reset password)
  const [mode, setMode] = useState('code')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [otp, setOtp] = useState('')
  const [remember, setRemember] = useState(false)
  const [show, setShow] = useState(false)
  const [sent, setSent] = useState(false)
  const [cool, setCool] = useState(0)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [info, setInfo] = useState('')

  useEffect(() => {
    if (cool <= 0) return
    const t = setTimeout(() => setCool(cool - 1), 1000)
    return () => clearTimeout(t)
  }, [cool])

  const switchTo = (m, msg = '') => {
    setMode(m); setSent(false); setOtp(''); setPassword(''); setConfirm('')
    setCool(0); setErr(''); setInfo(msg)
  }

  const run = async (fn) => {
    setErr(''); setInfo(''); setBusy(true)
    try { await fn() } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  const sendCode = () => run(async () => {
    const r = mode === 'forgot' ? await api.forgotPassword(email) : await api.sendCode(email)
    setSent(true); setOtp(''); setCool(30)
    setInfo(r.delivery === 'console'
      ? 'Email sending is not set up yet. The code is shown in the backend terminal.'
      : `Code sent to ${email}. It expires in 5 minutes.`)
  })

  const submit = (e) => {
    e.preventDefault()
    if (mode === 'forgot' && password !== confirm) return setErr('Passwords do not match')
    run(async () => {
      if (mode === 'code') {
        const r = await api.verifyOtp(email, otp, remember)
        api.setToken(r.token, remember); onLoggedIn(r.user)
      } else if (mode === 'password') {
        const r = await api.loginPassword(email, password, remember)
        api.setToken(r.token, remember); onLoggedIn(r.user)
      } else {
        await api.resetPassword(email, otp, password, confirm)
        switchTo('password', 'Password saved. Sign in with your new password.')
      }
    })
  }

  const canSubmit = !busy && (
    mode === 'code' ? otp.length === 6 :
    mode === 'password' ? email && password :
    otp.length === 6 && password && confirm)

  const heading = { code: 'Welcome back', password: 'Welcome back', forgot: 'Reset password' }[mode]
  const sub = {
    code: 'Enter your email, get a 6-digit code, and you are in.',
    password: 'Sign in with your email and password.',
    forgot: 'Get a code by email, then choose a new password.',
  }[mode]

  return (
    <div className="nl-page">
      <div className="nl-card">
        <aside className="nl-left">
          <div className="lock">
            <div className="rings"><i /><i /><i /></div>
            <svg className="shackle" viewBox="0 0 100 118" aria-hidden="true">
              <defs>
                <linearGradient id="metal" x1="0" x2="1" y1="0" y2="0">
                  <stop offset="0" stopColor="#9fb0aa" /><stop offset=".45" stopColor="#f6faf8" /><stop offset="1" stopColor="#8ea19a" />
                </linearGradient>
              </defs>
              <path d="M18 118 V50 A32 32 0 0 1 82 50 V118" fill="none" stroke="url(#metal)" strokeWidth="18" />
            </svg>
            <div className="lock-body">
              <i className="led" />
              <div className="keyhole"><span /></div>
            </div>
          </div>
          <small className="foot-l">SECURE ACCESS</small>
          <small className="foot-r"><b /> System Protected</small>
        </aside>

        <section className="nl-right">
          <div className="nl-form">
            <div className="brand-row"><span>∞</span> InsightLoop</div>
            <p className="eyebrow">AUTHENTICATION</p>
            <h1>{heading}</h1>
            <p className="lead">{sub}</p>

            {err && <div className="nl-msg err">{err}</div>}
            {info && <div className="nl-msg ok">{info}</div>}

            <form onSubmit={submit} noValidate>
              <div className="inset field">
                <input type="email" placeholder="hello@company.com" value={email} autoFocus
                  onChange={(e) => setEmail(e.target.value)} aria-label="Email address" />
                {mode !== 'password' && (
                  <button type="button" className="send" onClick={sendCode} disabled={busy || cool > 0 || !email}>
                    {cool > 0 ? `${cool}s` : sent ? 'RESEND' : 'SEND CODE'}
                  </button>
                )}
              </div>

              {mode !== 'password' && <CodeBoxes value={otp} onChange={setOtp} disabled={!sent} />}

              {mode !== 'code' && (
                <div className="inset field">
                  <input type={show ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'forgot' ? 'New password (8+ chars, with a number)' : 'Password'} aria-label="Password" />
                  <button type="button" className="eye" onClick={() => setShow(!show)} title={show ? 'Hide' : 'Show'}>{show ? '🙈' : '👁'}</button>
                </div>
              )}
              {mode === 'forgot' && (
                <div className="inset field">
                  <input type={show ? 'text' : 'password'} value={confirm} onChange={(e) => setConfirm(e.target.value)}
                    placeholder="Confirm new password" aria-label="Confirm password" />
                </div>
              )}

              {mode !== 'forgot' && (
                <label className="remember">
                  <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
                  <span>Keep me signed in for 30 days</span>
                </label>
              )}

              <button className="signin" disabled={!canSubmit}>
                {busy ? 'PLEASE WAIT…' : mode === 'forgot' ? 'SET PASSWORD' : 'SIGN IN'}
              </button>
            </form>

            <p className="secure">Protected by secure verification</p>

            <div className="links">
              {mode === 'forgot'
                ? <button type="button" onClick={() => switchTo('code')}>← BACK TO SIGN IN</button>
                : <button type="button" onClick={() => switchTo('forgot')}>FORGOT?</button>}
              {mode === 'code' && <button type="button" onClick={() => switchTo('password')}>USE PASSWORD</button>}
              {mode === 'password' && <button type="button" onClick={() => switchTo('code')}>USE EMAIL CODE</button>}
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
