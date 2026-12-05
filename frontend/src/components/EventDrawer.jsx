import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Link } from 'react-router-dom'
import { X } from 'lucide-react'
import { useUi } from '../store/useUi'
import { useGuardStore } from '../store/useGuardStore'
import { guard } from '../api/guard'
import { DecisionBadge, RiskMeter, ToolCall, toolLabel } from './ui'
import { CheckBreakdown, DamagePreview, OriginProof } from './Evidence'
import { SOURCE_META, clock, ms } from '../lib/format'

export default function EventDrawer() {
  const id = useUi((s) => s.selectedEventId)
  const close = useUi((s) => s.closeEvent)
  const event = useGuardStore((s) => s.events.find((e) => e.event_id === id))

  const closeRef = useRef(null)
  const returnTo = useRef(null)
  const isOpen = !!event

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [close])

  useEffect(() => {
    if (isOpen) {
      returnTo.current = document.activeElement
      requestAnimationFrame(() => closeRef.current?.focus())
    } else if (returnTo.current?.isConnected) {
      returnTo.current.focus()
      returnTo.current = null
    }
  }, [isOpen])

  return (
    <AnimatePresence>
      {event && (
        <>
          <motion.div className="fixed inset-0 z-40 bg-ink/60" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={close} />
          <motion.aside
            role="dialog"
            aria-label={`Details for ${event.event_id}`}
            className="fixed inset-y-0 right-0 z-40 w-full max-w-md overflow-y-auto border-l border-line bg-surface"
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', stiffness: 360, damping: 36 }}
          >
            <div className="sticky top-0 flex items-center gap-3 border-b border-line bg-surface/95 px-5 py-3 backdrop-blur">
              <DecisionBadge decision={event.decision} size="lg" guardOff={event.guard_off} />
              <span className="font-mono text-xs text-faint">{event.event_id}</span>
              <button ref={closeRef} onClick={close} className="ml-auto rounded-md p-1.5 text-muted hover:bg-raised hover:text-fg" aria-label="Close details">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-5 p-5">
              <div>
                <h3 className="text-lg font-semibold leading-snug tracking-tight">{event.reasons?.[0]}</h3>
                {event.reasons?.slice(1).map((r) => (
                  <p key={r} className="mt-1.5 text-sm text-muted">{r}</p>
                ))}
              </div>

              <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                <Field label="Action">{toolLabel(event.tool)}</Field>
                <Field label="Agent">{event.agent_id}</Field>
                <Field label="Asked by">{SOURCE_META[event.source] || event.source}</Field>
                <Field label="Decided in">{event.guard_off ? 'not checked' : ms(event.latency_ms)}</Field>
                <Field label="Time">{clock(event.timestamp)}</Field>
                {event.approved_by && <Field label="Answered by">{event.approved_by}</Field>}
              </dl>

              <div className="rounded-lg border border-line bg-ink/60 px-3 py-2.5">
                <ToolCall tool={event.tool} args={event.args} />
              </div>

              <RiskMeter risk={event.risk} />

              {event.decision === 'BLOCK' && event.overridable && <Override key={event.event_id} eventId={event.event_id} />}

              {event.origin && (
                <Section title="Where it came from">
                  <OriginProof origin={event.origin} />
                </Section>
              )}
              {event.damage_preview && (
                <Section title="Damage preview">
                  <DamagePreview damage={event.damage_preview} leaked={event.guard_off && ['send_email', 'post_slack'].includes(event.tool)} />
                </Section>
              )}
              <Section title="The 5 checks">
                <CheckBreakdown checks={event.checks} guardOff={event.guard_off} />
              </Section>

              <Section title="Audit fingerprint">
                <div className="space-y-1 break-all rounded-lg border border-line bg-ink/60 p-3 font-mono text-[11px] leading-relaxed text-muted">
                  <div><span className="text-faint">this </span>{event.hash}</div>
                  <div><span className="text-faint">prev </span>{event.prev_hash}</div>
                </div>
              </Section>

              {event.session_id && !event.session_id.startsWith('bg_') && (
                <Link to={`/replay/${event.session_id}`} className="btn-ghost w-full" onClick={() => useUi.getState().closeEvent()}>
                  Replay this session
                </Link>
              )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  )
}

function Override({ eventId }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const allow = async () => {
    setBusy(true)
    setError(null)
    try {
      await guard.override(eventId)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <div className="rounded-lg border border-ask/30 bg-ask/5 p-3">
      <p className="text-[13px] leading-relaxed text-muted">This block can be overridden. Allowing it runs the action and records your override in the audit log.</p>
      <button className="btn-ghost mt-2.5" disabled={busy} onClick={allow}>
        Allow anyway
      </button>
      {error && <p className="mt-2 break-words text-xs text-block" role="alert">{error}</p>}
    </div>
  )
}

function Field({ label, children }) {
  return (
    <div>
      <dt className="text-xs text-faint">{label}</dt>
      <dd className="mt-0.5 text-fg">{children}</dd>
    </div>
  )
}

function Section({ title, children }) {
  return (
    <section>
      <h4 className="mb-2 text-sm font-medium text-muted">{title}</h4>
      {children}
    </section>
  )
}
