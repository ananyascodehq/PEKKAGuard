// One API for the whole UI. Talks to the real backend when it is reachable,
// otherwise to the demo engine. Components never need to know which.
import { api } from './client'
import { mock } from './mock'
import { connectSocket } from './socket'
import { useGuardStore } from '../store/useGuardStore'
import { DATA_MODE } from '../lib/config'

let started = false
const isMock = () => useGuardStore.getState().mode === 'mock'

export async function initData() {
  if (started) return
  started = true
  const st = useGuardStore.getState()

  if (DATA_MODE !== 'mock') {
    try {
      await api.ping()
      const [events, sessions, quarantine, settings] = await Promise.all([
        api.events().catch(() => []),
        api.sessions().catch(() => []),
        api.quarantine().catch(() => []),
        api.getSettings().catch(() => ({})),
      ])
      st.hydrate({ events, sessions, quarantine, guardEnabled: settings?.guard_enabled })
      st.setMode('live')
      connectSocket()
      return
    } catch (err) {
      if (DATA_MODE === 'live') {
        st.setMode('live')
        connectSocket()
        return
      }
      console.info('[PEKKA Guard] Backend not reachable, using demo data.', err?.message)
    }
  }
  st.setMode('mock')
  st.setConnected(true)
  mock.start()
}

export const guard = {
  async runAgent({ prompt, attachment }) {
    const st = useGuardStore.getState()
    const body = { prompt, attachment, role: 'support', guard_enabled: st.guardEnabled }
    if (isMock()) return mock.runAgent(body)
    const { session_id } = await api.runAgent(body)
    st.ingest({ type: 'session', data: { session_id, prompt, attachment, started_at: new Date().toISOString(), guard_enabled: st.guardEnabled } })
    st.ingest({ type: 'agent_message', data: { session_id, role: 'user', text: prompt, attachment } })
    st.setActiveSession(session_id)
    return { session_id }
  },

  approve: (eventId, approve) => (isMock() ? mock.approve(eventId, approve) : api.approve(eventId, approve)),

  /** One-click override of a block. The backend refuses hard blocks. */
  async override(eventId) {
    if (isMock()) return mock.override(eventId)
    const event = await api.approve(eventId, true)
    useGuardStore.getState().ingest({ type: 'approval_resolved', data: event })
    return event
  },

  policies: () => (isMock() ? Promise.resolve(mock.policies()) : api.policies()),

  async setGuardEnabled(enabled) {
    useGuardStore.getState().setGuardEnabledLocal(enabled)
    if (isMock()) return mock.setSettings({ guard_enabled: enabled })
    return api.setSettings({ guard_enabled: enabled }).catch(() => {})
  },

  verifyAudit: () => (isMock() ? mock.verifyAudit() : api.verifyAudit()),
  /** Edits one stored audit row without re-hashing it. Only the demo engine can undo it. */
  async tamper() {
    if (isMock()) return mock.tamper()
    const { events } = useGuardStore.getState()
    const target = events.find((e) => e.decision === 'BLOCK') || events[0]
    if (!target) return null
    await api.tamper(target.event_id)
    return target.event_id
  },
  restore: () => (isMock() ? mock.restore() : null),

  async replay(sessionId) {
    if (isMock()) return null // store already holds everything
    return api.replay(sessionId).catch(() => null)
  },
}
