// REST client for Ananya's FastAPI backend. Endpoints match PLAN.md section 5.
import { API_URL } from '../lib/config'

async function req(path, { method = 'GET', body, timeout = 8000 } = {}) {
  const ctrl = new AbortController()
  const t = setTimeout(() => ctrl.abort(), timeout)
  try {
    const res = await fetch(`${API_URL}${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: ctrl.signal,
    })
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
  getSettings: () => req('/api/settings'),
  setSettings: (s) => req('/api/settings', { method: 'PUT', body: s }),
  runAgent: (body) => req('/api/agent/run', { method: 'POST', body, timeout: 15000 }),
  devTamper: (eventId) => req(`/api/dev/tamper/${encodeURIComponent(eventId)}`, { method: 'POST' }),
  approve: (eventId, approve, reason) =>
    req(`/api/approvals/${encodeURIComponent(eventId)}`, { method: 'POST', body: { approve, reason } }),
}
