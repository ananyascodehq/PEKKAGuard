// WebSocket connection to /ws/events with automatic reconnect.
import { WS_URL } from '../lib/config'
import { useGuardStore } from '../store/useGuardStore'

let ws = null
let retry = 0
let stopped = false

export function connectSocket() {
  stopped = false
  const { ingest, setConnected } = useGuardStore.getState()
  try {
    ws = new WebSocket(WS_URL)
  } catch {
    scheduleReconnect()
    return
  }
  ws.onopen = () => {
    retry = 0
    setConnected(true)
  }
  ws.onmessage = (e) => {
    try {
      ingest(JSON.parse(e.data))
    } catch {
      /* ignore malformed frames */
    }
  }
  ws.onclose = () => {
    setConnected(false)
    scheduleReconnect()
  }
  ws.onerror = () => ws?.close()
}

function scheduleReconnect() {
  if (stopped) return
  const delay = Math.min(10000, 500 * 2 ** retry++)
  setTimeout(connectSocket, delay)
}

export function disconnectSocket() {
  stopped = true
  ws?.close()
}
