export const DECISION_META = {
  ALLOW: { label: 'Allowed', color: '#3DD68C', text: 'text-allow', bg: 'bg-allow/10', ring: 'ring-allow/30' },
  ASK: { label: 'Needs approval', color: '#F5B83D', text: 'text-ask', bg: 'bg-ask/10', ring: 'ring-ask/30' },
  PENDING: { label: 'Waiting for you', color: '#F5B83D', text: 'text-ask', bg: 'bg-ask/10', ring: 'ring-ask/30' },
  BLOCK: { label: 'Blocked', color: '#F2555A', text: 'text-block', bg: 'bg-block/10', ring: 'ring-block/30' },
}

export const TOOL_META = {
  read_file: { label: 'Read file', verb: 'read' },
  send_email: { label: 'Send email', verb: 'email' },
  post_slack: { label: 'Post to Slack', verb: 'post' },
  query_db: { label: 'Query database', verb: 'query' },
}

export const CHECK_META = {
  identity: { label: 'Role & identity', hint: 'Is this agent allowed to use this tool, path or recipient?' },
  injection: { label: 'Hidden instructions', hint: 'Did text from a document, page or email try to give orders?' },
  secrets: { label: 'Secrets & personal data', hint: 'Would API keys, passwords, Aadhaar or PAN numbers leave?' },
  dataflow: { label: 'Where data came from', hint: 'Was this action triggered by untrusted content?' },
  risk: { label: 'Risk score', hint: 'All signals combined into one score from 0 to 100.' },
}

export const SOURCE_META = {
  user: 'You',
  document: 'Document',
  web: 'Web page',
  email: 'Email',
  plugin: 'Plugin',
}

export function argSummary(tool, args = {}) {
  if (tool === 'read_file') return args.path
  if (tool === 'send_email') return `to ${args.to}`
  if (tool === 'post_slack') return 'to the team channel'
  if (tool === 'query_db') return args.query || args.sql || args.table || ''
  return JSON.stringify(args)
}

/** True when the guard flagged this call because its source is quarantined. The backend makes
 *  that an ASK (+40), the demo engine a BLOCK, so callers check the decision separately. */
export function isQuarantineHit(e) {
  if (!e) return false
  return [...(e.reasons || []), ...(e.checks || []).map((c) => c.detail)].some((t) => /quarantin/i.test(t || ''))
}

/** One plain-English sentence explaining a decision. */
export function plainReason(e) {
  if (!e) return ''
  if (e.decision === 'BLOCK' && e.reasons?.length) return e.reasons[0]
  if ((e.decision === 'ASK' || e.decision === 'PENDING') && e.reasons?.length) return e.reasons[0]
  if (e.reasons?.length) return e.reasons[0]
  return 'Nothing risky found.'
}

export function timeAgo(iso) {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  if (s < 5) return 'just now'
  if (s < 60) return `${s}s ago`
  const m = Math.round(s / 60)
  if (m < 60) return `${m}m ago`
  const h = Math.round(m / 60)
  if (h < 24) return `${h}h ago`
  return `${Math.round(h / 24)}d ago`
}

export function clock(iso) {
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
}

export const ms = (n) => (n == null ? '–' : n < 10 ? `${n.toFixed(1)} ms` : `${Math.round(n)} ms`)
