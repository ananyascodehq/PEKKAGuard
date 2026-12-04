import { create } from 'zustand'
import { RISK } from '../lib/config'

const MAX_EVENTS = 400

function upsertEvent(list, ev) {
  const i = list.findIndex((e) => e.event_id === ev.event_id)
  if (i === -1) return [ev, ...list].slice(0, MAX_EVENTS)
  const next = list.slice()
  next[i] = { ...list[i], ...ev }
  return next
}

function touchSession(sessions, id, patch = {}) {
  const prev = sessions[id] || { session_id: id, messages: [], started_at: new Date().toISOString() }
  return { ...sessions, [id]: { ...prev, ...patch } }
}

/**
 * Single store for both modes. Live mode feeds it from the backend WebSocket,
 * mock mode feeds it from the demo engine, using the exact same message shapes
 * (PLAN.md section 5).
 */
export const useGuardStore = create((set, get) => ({
  mode: 'connecting', // connecting | live | mock
  connected: false,
  guardEnabled: true,
  ambient: true,

  events: [],
  sessions: {},
  activeSessionId: null,
  runningSessionId: null,
  pendingIds: [],
  quarantine: [],
  outbox: [], // emails that actually left (guard off)
  lastFlash: null, // newest event, used by the ring

  setMode: (mode) => set({ mode }),
  setConnected: (connected) => set({ connected }),
  setGuardEnabledLocal: (guardEnabled) => set({ guardEnabled }),
  setAmbient: (ambient) => set({ ambient }),
  setActiveSession: (id) => set({ activeSessionId: id }),
  setRunning: (id) => set({ runningSessionId: id }),

  hydrate: ({ events = [], sessions = [], quarantine = [], guardEnabled }) =>
    set((s) => {
      let sess = { ...s.sessions }
      sessions.forEach((x) => {
        sess = touchSession(sess, x.session_id, x)
      })
      return {
        events: events.slice().sort((a, b) => b.timestamp.localeCompare(a.timestamp)).slice(0, MAX_EVENTS),
        sessions: sess,
        quarantine,
        pendingIds: events.filter((e) => e.decision === 'PENDING').map((e) => e.event_id),
        guardEnabled: guardEnabled ?? s.guardEnabled,
      }
    }),

  /** Handles one WebSocket message: { type, data } */
  ingest: (msg) => {
    const { type, data } = msg
    if (!data) return
    set((s) => {
      switch (type) {
        case 'event':
        case 'approval_required':
        case 'approval_resolved': {
          const events = upsertEvent(s.events, data)
          let pendingIds = s.pendingIds.filter((id) => id !== data.event_id)
          if (data.decision === 'PENDING') pendingIds = [...pendingIds, data.event_id]
          let sessions = s.sessions
          if (data.session_id && s.sessions[data.session_id]) {
            const sess = s.sessions[data.session_id]
            const ids = sess.eventIds || []
            if (!ids.includes(data.event_id)) sessions = touchSession(sessions, data.session_id, { eventIds: [...ids, data.event_id] })
          }
          const isNew = type === 'event' || type === 'approval_required'
          return { events, pendingIds, sessions, lastFlash: isNew ? { ...data, _t: performance.now() } : s.lastFlash }
        }
        case 'agent_message': {
          const sess = s.sessions[data.session_id] || { session_id: data.session_id, messages: [] }
          const message = { id: `${data.session_id}-${sess.messages.length}`, ts: data.timestamp || new Date().toISOString(), ...data }
          return { sessions: touchSession(s.sessions, data.session_id, { messages: [...sess.messages, message] }) }
        }
        case 'session': // demo + optional backend extension: session metadata
          return { sessions: touchSession(s.sessions, data.session_id, data) }
        case 'quarantine':
          return { quarantine: [data, ...s.quarantine.filter((q) => q.hash !== data.hash)] }
        case 'outbox':
          return { outbox: [data, ...s.outbox] }
        case 'settings':
          return { guardEnabled: data.guard_enabled }
        default:
          return {}
      }
    })
  },
}))

// ---- derived selectors -----------------------------------------------------

// An answered ASK ends up ALLOW or BLOCK, so the risk band is what says a person was asked.
export function wasAsked(e) {
  if (e.decision === 'ASK' || e.decision === 'PENDING') return true
  return !e.guard_off && e.risk >= RISK.askFrom && e.risk < RISK.blockFrom
}

export function computeStats(events) {
  const total = events.length
  let allowed = 0, asked = 0, blocked = 0, lat = 0, latN = 0
  for (const e of events) {
    if (wasAsked(e)) asked++
    else if (e.decision === 'ALLOW') allowed++
    else blocked++
    if (e.latency_ms != null) { lat += e.latency_ms; latN++ }
  }
  return { total, allowed, asked, blocked, avg_latency_ms: latN ? lat / latN : 0 }
}

/** Buckets events into `n` time slots over the last `windowS` seconds for sparklines. */
export function buckets(events, decision, n = 24, windowS = 240) {
  const now = Date.now()
  const out = new Array(n).fill(0)
  const size = (windowS * 1000) / n
  for (const e of events) {
    if (decision === 'ASK' ? !wasAsked(e) : decision && (e.decision !== decision || wasAsked(e))) continue
    const age = now - new Date(e.timestamp).getTime()
    if (age < 0 || age > windowS * 1000) continue
    const idx = n - 1 - Math.floor(age / size)
    if (idx >= 0) out[idx]++
  }
  return out
}
