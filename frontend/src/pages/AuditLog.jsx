import { useEffect, useMemo, useRef, useState } from 'react'
import { ShieldAlert, CheckCircle2, Loader2, FlaskConical, Undo2, Search, Link2 } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { useUi } from '../store/useUi'
import { guard } from '../api/guard'
import { DecisionBadge, ToolCall } from '../components/ui'
import { DECISION_META, argSummary, clock } from '../lib/format'

const FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'BLOCK', label: 'Blocked' },
  { id: 'ASK', label: 'Asked' },
  { id: 'ALLOW', label: 'Allowed' },
]

const shortHash = (h) => (h ? `${h.slice(0, 8)}…` : '—')

export default function AuditLog() {
  const events = useGuardStore((s) => s.events)
  const isDemo = useGuardStore((s) => s.mode === 'mock')

  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [verify, setVerify] = useState(null) // null | 'loading' | { valid, total, broken_at }
  const [tamperedId, setTamperedId] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const [tamperError, setTamperError] = useState(null)
  const rowRefs = useRef({})

  // chain order: oldest first, so each row's "prev hash" visually points at the row above it
  const chainOrder = useMemo(() => events.slice().sort((a, b) => a.timestamp.localeCompare(b.timestamp)), [events])

  const brokenIndex = verify && verify !== 'loading' && !verify.valid ? chainOrder.findIndex((e) => e.event_id === verify.broken_at) : -1
  const compromisedIds = useMemo(() => {
    if (brokenIndex < 0) return new Set()
    return new Set(chainOrder.slice(brokenIndex).map((e) => e.event_id))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brokenIndex, chainOrder])

  const q = search.trim().toLowerCase()
  const rows = useMemo(
    () =>
      chainOrder.filter((e) => {
        if (filter !== 'all' && e.decision !== filter && !(filter === 'ASK' && e.decision === 'PENDING')) return false
        if (!q) return true
        return e.agent_id?.toLowerCase().includes(q) || e.tool?.toLowerCase().includes(q) || argSummary(e.tool, e.args).toLowerCase().includes(q)
      }),
    [chainOrder, filter, q],
  )

  useEffect(() => {
    if (brokenIndex < 0) return
    rowRefs.current[verify.broken_at]?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center' })
  }, [brokenIndex, verify])

  const runVerify = async () => {
    setVerify('loading')
    const result = await guard.verifyAudit()
    setVerify(result)
  }

  const simulateTamper = async () => {
    // a live backend cannot undo this, so ask for a second click first
    if (!isDemo && !confirming) return setConfirming(true)
    setConfirming(false)
    setTamperError(null)
    try {
      const id = await guard.tamper()
      if (id) {
        setTamperedId(id)
        setVerify(null)
      }
    } catch (err) {
      setTamperError(err.message)
    }
  }

  const undo = () => {
    guard.restore()
    setTamperedId(null)
    setVerify(null)
  }

  return (
    <div className="mx-auto max-w-[1600px] space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Audit log</h1>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          Each row's fingerprint is built from its own data plus the row before it, so editing anything after the fact breaks every link that follows.
        </p>
      </div>

      <div className="panel px-4 py-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn-brand" onClick={runVerify} disabled={verify === 'loading'}>
            {verify === 'loading' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Link2 className="h-4 w-4" />}
            Verify chain
          </button>
          <button className="btn-ghost" onClick={simulateTamper} disabled={!!tamperedId || events.length === 0}>
            <FlaskConical className="h-4 w-4" />
            {confirming ? 'Confirm: edit a real row' : 'Simulate tampering'}
          </button>
          {isDemo && (
            <button className="btn-ghost" onClick={undo} disabled={!tamperedId}>
              <Undo2 className="h-4 w-4" />
              Undo
            </button>
          )}
          {confirming && (
            <button className="btn-ghost" onClick={() => setConfirming(false)}>
              Cancel
            </button>
          )}
          <span className="ml-auto text-xs text-faint">
            {rows.length} of {events.length} rows
          </span>
        </div>

        {confirming && (
          <p className="mt-3 text-[13px] text-ask">This permanently edits a row in the backend's audit database. Verification will keep failing until that database is reset.</p>
        )}
        {tamperError && <p className="mt-3 break-words text-[13px] text-block" role="alert">{tamperError}</p>}
        {!isDemo && tamperedId && !verify && <p className="mt-3 text-[13px] text-muted">Edited {tamperedId} behind the log's back. Now verify the chain.</p>}

        <VerifyBanner verify={verify} />

        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line pt-3">
          <div className="flex gap-0.5 rounded-lg bg-ink p-0.5" role="tablist" aria-label="Filter by decision">
            {FILTERS.map((f) => (
              <button
                key={f.id}
                role="tab"
                aria-selected={filter === f.id}
                onClick={() => setFilter(f.id)}
                className={`rounded-md px-2.5 py-1 text-xs transition-colors ${filter === f.id ? 'bg-raised text-fg' : 'text-muted hover:text-fg'}`}
              >
                {f.label}
              </button>
            ))}
          </div>
          <div className="relative ml-auto w-full max-w-[220px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-faint" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search agent or path"
              className="w-full rounded-lg border border-line bg-ink/60 py-1.5 pl-8 pr-2.5 text-sm text-fg placeholder:text-faint focus:border-line-strong focus:outline-none"
            />
          </div>
        </div>
      </div>

      <div className="panel overflow-hidden">
        <div className="max-h-[65vh] overflow-auto">
          <table className="w-full min-w-[760px] border-collapse text-left text-[13px]">
            <thead className="sticky top-0 z-10 bg-surface text-xs text-faint">
              <tr className="border-b border-line">
                <Th>Time</Th>
                <Th>Event</Th>
                <Th>Agent</Th>
                <Th>Action</Th>
                <Th>Decision</Th>
                <Th>Risk</Th>
                <Th>Hash</Th>
                <Th>Prev hash</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((e) => {
                const isBroken = e.event_id === verify?.broken_at
                const isCompromised = compromisedIds.has(e.event_id) && !isBroken
                return (
                  <tr
                    key={e.event_id}
                    ref={(el) => (rowRefs.current[e.event_id] = el)}
                    onClick={() => useUi.getState().openEvent(e.event_id)}
                    onKeyDown={(ev) => {
                      if (ev.key === 'Enter' || ev.key === ' ') {
                        ev.preventDefault()
                        useUi.getState().openEvent(e.event_id)
                      }
                    }}
                    tabIndex={0}
                    aria-label={`${e.event_id}, ${e.tool}, ${e.decision.toLowerCase()}, open details`}
                    className={`cursor-pointer border-b border-line/60 transition-colors hover:bg-raised/50 focus-visible:bg-raised/70 focus-visible:outline-offset-[-2px] ${
                      isBroken ? 'bg-block/15 ring-1 ring-inset ring-block/50' : isCompromised ? 'bg-block/[0.06]' : ''
                    }`}
                  >
                    <Td className="whitespace-nowrap font-mono text-faint">{clock(e.timestamp)}</Td>
                    <Td className="whitespace-nowrap font-mono text-faint">
                      {e.event_id}
                      {isBroken && <ShieldAlert className="ml-1.5 inline h-3.5 w-3.5 text-block" />}
                      {isCompromised && <span className="ml-1.5 text-[10px] text-block/80">unverifiable</span>}
                    </Td>
                    <Td className="whitespace-nowrap text-muted">{e.agent_id}</Td>
                    <Td className="min-w-0 max-w-[260px]">
                      <div className="truncate" title={`${e.tool}(${JSON.stringify(e.args)})`}>
                        <ToolCall tool={e.tool} args={e.args} />
                      </div>
                    </Td>
                    <Td>
                      <DecisionBadge decision={e.decision} guardOff={e.guard_off} />
                    </Td>
                    <Td className="font-mono tabular-nums" style={{ color: e.risk >= 71 ? '#F2555A' : e.risk >= 30 ? '#F5B83D' : '#3DD68C' }}>
                      {e.risk}
                    </Td>
                    <Td className="whitespace-nowrap font-mono text-faint">{shortHash(e.hash)}</Td>
                    <Td className="whitespace-nowrap font-mono text-faint">{shortHash(e.prev_hash)}</Td>
                  </tr>
                )
              })}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-sm text-muted">
                    Nothing matches this filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

function Th({ children }) {
  return <th className="whitespace-nowrap px-3 py-2.5 font-medium">{children}</th>
}
function Td({ children, className = '', style }) {
  return (
    <td className={`px-3 py-2.5 ${className}`} style={style}>
      {children}
    </td>
  )
}

function VerifyBanner({ verify }) {
  if (!verify) return null
  if (verify === 'loading')
    return (
      <div className="mt-3 flex items-center gap-2 rounded-lg border border-line bg-ink/40 px-3.5 py-2.5 text-sm text-muted">
        <Loader2 className="h-4 w-4 animate-spin" /> Checking every fingerprint in the chain…
      </div>
    )
  if (verify.valid)
    return (
      <div className="mt-3 flex items-center gap-2 rounded-lg border border-allow/30 bg-allow/10 px-3.5 py-2.5 text-sm font-medium text-allow">
        <CheckCircle2 className="h-4 w-4" /> All {verify.total} rows intact. Every fingerprint matches the one before it.
      </div>
    )
  return (
    <div className="mt-3 rounded-lg border border-block/40 bg-block/10 px-3.5 py-2.5">
      <div className="flex items-center gap-2 text-sm font-medium text-block">
        <ShieldAlert className="h-4 w-4" /> Tampered at {verify.broken_at}
      </div>
      <p className="mt-1 text-[13px] leading-relaxed text-block/90">
        {verify.broken_at}'s stored data was changed after it was written, so its fingerprint no longer matches what was sealed at the time. Every row chained after it is unverifiable too, highlighted below.
      </p>
    </div>
  )
}
