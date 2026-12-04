// Demo-only hash for the mock audit chain (the real backend uses SHA-256).
// Produces a stable 64-char hex string so the UI looks identical in both modes.
export function demoHash(input) {
  let out = ''
  let h1 = 0x811c9dc5
  for (let round = 0; round < 8; round++) {
    let h = h1 ^ (round * 0x9e3779b1)
    for (let i = 0; i < input.length; i++) {
      h ^= input.charCodeAt(i)
      h = Math.imul(h, 0x01000193) >>> 0
    }
    h1 = h
    out += h.toString(16).padStart(8, '0')
  }
  return out
}

export function eventPayload(e) {
  // Fields that are sealed into the chain. Approval fields change later, so they are excluded.
  const { event_id, session_id, timestamp, agent_id, tool, args, source, risk } = e
  return JSON.stringify({ event_id, session_id, timestamp, agent_id, tool, args, source, risk })
}
