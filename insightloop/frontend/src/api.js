export const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

// ---- token storage ("Remember me" -> localStorage, otherwise sessionStorage)
const KEY = 'il_token'
export const getToken = () => {
  try { return localStorage.getItem(KEY) || sessionStorage.getItem(KEY) } catch { return null }
}
export const setToken = (t, remember) => {
  try { (remember ? localStorage : sessionStorage).setItem(KEY, t) } catch { /* ignore */ }
}
export const clearToken = () => {
  try { localStorage.removeItem(KEY); sessionStorage.removeItem(KEY) } catch { /* ignore */ }
}

async function req(path, opts = {}) {
  const token = getToken()
  const headers = {
    ...(opts.body && !(opts.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
  const r = await fetch(API + path, { ...opts, headers })
  if (!r.ok) {
    // expired / invalid session -> go back to the login page
    if (r.status === 401 && (!path.startsWith('/auth/') || path === '/auth/me')) {
      clearToken()
      window.dispatchEvent(new Event('il-logout'))
    }
    let msg = r.statusText
    try {
      const j = await r.json()
      msg = typeof j.detail === 'string' ? j.detail : 'Please check the entered details.'
    } catch { /* ignore */ }
    throw new Error(msg)
  }
  return r.json()
}
const post = (path, body) => req(path, { method: 'POST', body: JSON.stringify(body) })

// ---- auth
export const sendCode = (email) => post('/auth/send-code', { email })
export const verifyOtp = (email, otp, remember) => post('/auth/verify-otp', { email, otp, remember })
export const loginPassword = (email, password, remember) => post('/auth/login-password', { email, password, remember })
export const forgotPassword = (email) => post('/auth/forgot-password', { email })
export const resetPassword = (email, otp, new_password, confirm_password) =>
  post('/auth/reset-password', { email, otp, new_password, confirm_password })
export const me = () => req('/auth/me')
export const updateMe = (name) => req('/auth/me', { method: 'PUT', body: JSON.stringify({ name }) })

// ---- data
export const getAnalytics = (days) => req(`/analytics?days=${days}`)
export const getFeedback = (q = '', status = '') =>
  req(`/feedback?q=${encodeURIComponent(q)}&status=${status}`)
export const addFeedback = (body) => post('/feedback', body)
export const reviewFeedback = (id, sentiment) =>
  req(`/feedback/${id}/review`, { method: 'PUT', body: JSON.stringify({ reviewed_sentiment: sentiment }) })
export const uploadFeedback = (file) => {
  const fd = new FormData()
  fd.append('file', file)
  return req('/feedback/upload', { method: 'POST', body: fd })
}
export const getBreakdown = (days) => req(`/analytics/breakdown?days=${days}`)
export const getInsights = () => req('/insights')
export const clearData = () => post('/admin/clear', {})
export const loadDemo = () => post('/admin/seed', {})
export const ping = () => req('/')
