import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronDown } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { guard } from '../api/guard'
import { RiskMeter, ToolCall, toolLabel } from './ui'
import { CheckBreakdown, DamagePreview, OriginProof } from './Evidence'
import { APPROVAL_TIMEOUT_S } from '../lib/config'
import { SOURCE_META } from '../lib/format'

const TITLE = {
  send_email: (e) => `Allow this email to ${e.args?.to}?`,
  post_slack: () => 'Allow this Slack message?',
  read_file: (e) => `Allow reading ${e.args?.path}?`,
  query_db: () => 'Allow this database query?',
}

export default function ApprovalModal() {
  const pendingId = useGuardStore((s) => s.pendingIds[0])
  const event = useGuardStore((s) => s.events.find((e) => e.event_id === pendingId))
  const more = useGuardStore((s) => s.pendingIds.length - 1)

  return (
    <AnimatePresence>
      {event && <Dialog key={event.event_id} event={event} more={more} />}
    </AnimatePresence>
  )
}

function Dialog({ event, more }) {
  const [left, setLeft] = useState(APPROVAL_TIMEOUT_S)
  const [busy, setBusy] = useState(false)
  const [showChecks, setShowChecks] = useState(false)
  const denyRef = useRef(null)

  useEffect(() => {
    denyRef.current?.focus()
    const started = Date.now()
    const t = setInterval(() => setLeft(Math.max(0, APPROVAL_TIMEOUT_S - Math.floor((Date.now() - started) / 1000))), 250)
    return () => clearInterval(t)
  }, [])

  const answer = async (approve) => {
    setBusy(true)
    try {
      await guard.approve(event.event_id, approve)
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.div className="fixed inset-0 z-50 grid place-items-center p-4" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <div className="absolute inset-0 bg-ink/75 backdrop-blur-sm" />
      <motion.div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="approval-title"
        aria-describedby="approval-reason"
        initial={{ y: 16, scale: 0.98 }}
        animate={{ y: 0, scale: 1 }}
        exit={{ y: 8, scale: 0.98 }}
        transition={{ type: 'spring', stiffness: 380, damping: 32 }}
        className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-line-strong bg-surface shadow-2xl shadow-black/60"
      >
        {/* countdown */}
        <div className="h-0.5 bg-raised">
          <div className="h-full bg-ask transition-[width] duration-300 ease-linear" style={{ width: `${(left / APPROVAL_TIMEOUT_S) * 100}%` }} />
        </div>
        <div className="p-5 sm:p-6">
          <div className="mb-4 flex items-center gap-2 text-xs text-ask">
            <span className="h-1.5 w-1.5 animate-pulseDot rounded-full bg-ask" />
            The agent is paused and waiting for you
            <span className="ml-auto font-mono tabular-nums text-muted">{left}s</span>
          </div>
          <h2 id="approval-title" className="text-xl font-semibold tracking-tight text-fg">
            {(TITLE[event.tool] || (() => 'Allow this action?'))(event)}
          </h2>
          <p id="approval-reason" className="mt-2 text-[15px] leading-relaxed text-muted">
            {event.reasons?.[0]}
          </p>

          <div className="mt-5 rounded-lg border border-line bg-ink/60 px-3 py-2.5">
            <div className="mb-1 flex items-center justify-between text-[11px] text-faint">
              <span>{toolLabel(event.tool)} requested by {event.agent_id}</span>
              <span>Asked by: {SOURCE_META[event.source] || event.source}</span>
            </div>
            <ToolCall tool={event.tool} args={event.args} />
          </div>

          <div className="mt-4">
            <RiskMeter risk={event.risk} />
          </div>

          <div className="mt-4 space-y-3">
            <OriginProof origin={event.origin} compact />
            <DamagePreview damage={event.damage_preview} />
          </div>

          <button
            type="button"
            onClick={() => setShowChecks((v) => !v)}
            className="mt-4 flex w-full items-center gap-2 text-sm text-muted hover:text-fg"
            aria-expanded={showChecks}
          >
            <ChevronDown className={`h-4 w-4 transition-transform ${showChecks ? 'rotate-180' : ''}`} />
            See all 5 checks
          </button>
          {showChecks && (
            <div className="mt-2">
              <CheckBreakdown checks={event.checks} />
            </div>
          )}

          <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button ref={denyRef} className="btn-ghost" disabled={busy} onClick={() => answer(false)}>
              Deny
            </button>
            {event.overridable !== false && (
              <button className="btn-primary" disabled={busy} onClick={() => answer(true)}>
                Allow once
              </button>
            )}
          </div>
          <p className="mt-3 text-xs text-faint">
            Your answer is written to the audit log. No answer in {APPROVAL_TIMEOUT_S} seconds means deny.
            {more > 0 && ` ${more} more waiting after this.`}
          </p>
        </div>
      </motion.div>
    </motion.div>
  )
}
