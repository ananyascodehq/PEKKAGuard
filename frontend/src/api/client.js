// REST client for Ananya's FastAPI backend. Endpoints match PLAN.md section 5.
import { API_URL } from '../lib/config'

// The human operator's key. Typed in at runtime and kept for this tab only: a VITE_ variable
// would ship it to everyone who loads the page.
const TOKEN_KEY = 'pekka.operatorToken'
let operatorToken = ''
try {
  operatorToken = sessionStorage.getItem(TOKEN_KEY) || ''
} catch {
  /* storage blocked: the token lasts until reload */
}

function askForToken() {
  const token = window.prompt('Operator token (OPERATOR_TOKEN, or the one the backend printed at startup)')?.trim()
  if (!token) return false
  operatorToken = token
  try {
    sessionStorage.setItem(TOKEN_KEY, token)
  } catch {
    /* ignore */
  }
  return true
}

// operator: send the token. ask: on 401, prompt for it and retry once (user actions only).
async function req(path, { method = 'GET', body, timeout = 8000, operator = false, ask = operator } = {}) {
  const ctrl = new AbortController()
  const t = setTimeout(() => ctrl.abort(), timeout)
  try {
    const res = await fetch(`${API_URL}${path}`, {
      method,
      headers: {
        ...(body && { 'Content-Type': 'application/json' }),
        ...(operator && operatorToken && { Authorization: `Bearer ${operatorToken}` }),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: ctrl.signal,
    })
    if (res.status === 401 && ask && askForToken()) {
      return req(path, { method, body, timeout, operator, ask: false })
    }
    if (!res.ok) {
      const text = await res.text().catch(() => '')
      throw new Error(`${method} ${path} failed (${res.status}) ${text}`.trim())
    }
    return res.status === 204 ? null : res.json()
  } finally {
    clearTimeout(t)
  }
}

export const api = {
  ping: () => req('/api/stats', { timeout: 1200 }),
  stats: () => req('/api/stats'),
  events: (sessionId) => req(`/api/events${sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : ''}`),
  sessions: () => req('/api/sessions'),
  replay: (id) => req(`/api/sessions/${encodeURIComponent(id)}/replay`),
  audit: () => req('/api/audit'),
  verifyAudit: () => req('/api/audit/verify'),
  policies: () => req('/api/policies'),
  quarantine: () => req('/api/quarantine'),
  getSettings: () => req('/api/settings', { operator: true, ask: false }),
  setSettings: (s) => req('/api/settings', { method: 'PUT', body: s, operator: true }),
  runAgent: (body) => req('/api/agent/run', { method: 'POST', body, timeout: 15000, operator: true }),
  devTamper: (eventId) => req(`/api/dev/tamper/${encodeURIComponent(eventId)}`, { method: 'POST', operator: true }),
  approve: (eventId, approve, reason) =>
    req(`/api/approvals/${encodeURIComponent(eventId)}`, { method: 'POST', body: { approve, reason }, operator: true }),
}
