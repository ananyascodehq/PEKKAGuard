import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { Play, Pause, RotateCcw, ChevronDown, ShieldCheck, ShieldOff, FileText } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { guard } from '../api/guard'
import { DecisionBadge, RiskMeter, ToolCall } from '../components/ui'
import { CheckBreakdown, OriginProof, DamagePreview } from '../components/Evidence'
import { DECISION_META, clock, timeAgo, plainReason } from '../lib/format'
import { Skeleton, SkeletonRows } from '../components/Skeleton'

const AUTO_OPEN = ['BLOCK', 'ASK', 'PENDING']

function holdFor(item, reduce) {
  if (reduce) return 60
  if (item.kind === 'event') {
    if (item.e.decision === 'BLOCK') return 1700
    if (item.e.decision === 'ASK' || item.e.decision === 'PENDING') return 1500
    return 900
  }
  if (item.m.role === 'guard') return 1300
  return 800
}

// sessions loaded from the backend carry no guard flag, but their events do
function guardWasOff(session, events) {
  return session.guard_enabled === false || events.some((e) => e.session_id === session.session_id && e.guard_off)
}

function buildSessionList(sessions, events) {
  return Object.values(sessions)
    .filter((s) => s.session_id && !s.session_id.startsWith('bg_'))
    .map((s) => {
      const counts = { BLOCK: 0, ASK: 0, ALLOW: 0 }
      for (const e of events) {
        if (e.session_id !== s.session_id) continue
        if (e.decision === 'PENDING') counts.ASK++
        else if (counts[e.decision] != null) counts[e.decision]++
      }
      return { id: s.session_id, prompt: s.prompt, started_at: s.started_at, guard_enabled: !guardWasOff(s, events), counts }
    })
    .sort((a, b) => (b.started_at || '').localeCompare(a.started_at || ''))
}

function buildTimeline(session, events) {
  if (!session) return []
  const evs = events.filter((e) => e.session_id === session.session_id).map((e) => ({ kind: 'event', key: e.event_id, ts: e.timestamp, e }))
  const msgs = (session.messages || []).filter((m) => m.role !== 'tool').map((m) => ({ kind: 'msg', key: m.id || `${m.role}-${m.ts}`, ts: m.ts || m.timestamp, m }))
  return [...msgs, ...evs].sort((a, b) => a.ts.localeCompare(b.ts))
}

export default function Replay() {
  const { sessionId: paramId } = useParams()
  const navigate = useNavigate()
  const sessions = useGuardStore((s) => s.sessions)
  const events = useGuardStore((s) => s.events)
  const mode = useGuardStore((s) => s.mode)

  const list = useMemo(() => buildSessionList(sessions, events), [sessions, events])
  const fallbackId = sessions.ses_041 ? 'ses_041' : list[0]?.id || null
  const activeId = paramId || fallbackId

  const replayFetched = useRef(new Set())
  useEffect(() => {
    if (!activeId || mode !== 'live' || replayFetched.current.has(activeId)) return
    const sess = sessions[activeId]
    const hasMessages = (sess?.messages?.length ?? 0) > 0
    const hasEvents = events.some((e) => e.session_id === activeId)
    if (hasMessages && hasEvents) return
    replayFetched.current.add(activeId)
    guard.replay(activeId).then((data) => {
      if (!data) return
      const evs = Array.isArray(data) ? data : data.events || []
      const msgs = Array.isArray(data) ? [] : data.messages || []
      const store = useGuardStore.getState()
      evs.forEach((e) => store.ingest({ type: 'event', data: e }))
      msgs.forEach((m) => store.ingest({ type: 'agent_message', data: m }))
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, mode])

  const stored = activeId ? sessions[activeId] : null
  const session = useMemo(() => (stored ? { ...stored, guard_enabled: !guardWasOff(stored, events) } : null), [stored, events])
  const timeline = useMemo(() => buildTimeline(session, events), [session, events])

  return (
    <div className="mx-auto max-w-[1600px] space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Attack replay</h1>
        <p className="mt-1 text-sm text-muted">Pick a session and press Play to see how it unfolded, step by step, and exactly where PEKKA Guard stepped in.</p>
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
        {mode === 'connecting' ? (
          <div className="panel overflow-hidden">
            <SkeletonRows rows={6} />
          </div>
        ) : (
          <SessionList list={list} activeId={activeId} onSelect={(id) => navigate(`/replay/${id}`)} />
        )}
        <div className="min-w-0">
          {mode === 'connecting' ? (
            <Skeleton className="h-96 w-full rounded-xl" />
          ) : session ? (
            <SessionReplay key={activeId} session={session} timeline={timeline} />
          ) : (
            <div className="panel px-5 py-10 text-center text-sm text-muted">No sessions yet. Run the attack demo from the dashboard first.</div>
          )}
        </div>
      </div>
    </div>
  )
}

function SessionList({ list, activeId, onSelect }) {
  return (
    <section className="panel flex max-h-[70vh] flex-col lg:max-h-[calc(100vh-220px)]" aria-label="Agent sessions">
      <div className="border-b border-line px-4 py-3">
        <h2 className="text-sm font-medium">Sessions</h2>
        <p className="mt-0.5 text-xs text-muted">Pick one to replay it step by step.</p>
      </div>
      <ul className="flex-1 divide-y divide-line overflow-y-auto">
        {list.map((s) => (
          <li key={s.id}>
            <button
              onClick={() => onSelect(s.id)}
              aria-current={s.id === activeId}
              className={`w-full px-4 py-3 text-left transition-colors hover:bg-raised/60 ${s.id === activeId ? 'bg-raised' : ''}`}
            >
              <div className="flex items-center gap-2 text-xs text-faint">
                <span>{s.started_at ? timeAgo(s.started_at) : '—'}</span>
                {s.guard_enabled === false && (
                  <span className="inline-flex items-center gap-1 font-medium text-block">
                    <ShieldOff className="h-3 w-3" /> Guard off
                  </span>
                )}
              </div>
              <div className="mt-1 line-clamp-2 text-[13.5px] leading-snug text-fg">{s.prompt || 'Untitled session'}</div>
              <div className="mt-1.5 flex items-center gap-3 text-xs">
                {s.counts.BLOCK > 0 && <span className="font-medium text-block">{s.counts.BLOCK} blocked</span>}
                {s.counts.ASK > 0 && <span className="font-medium text-ask">{s.counts.ASK} asked</span>}
                {s.counts.ALLOW > 0 &&
                  (s.guard_enabled === false ? (
                    <span className="font-medium text-block">{s.counts.ALLOW} ran unchecked</span>
                  ) : (
                    <span className="text-muted">{s.counts.ALLOW} allowed</span>
                  ))}
                {s.counts.BLOCK + s.counts.ASK + s.counts.ALLOW === 0 && <span className="text-faint">No tool calls yet</span>}
              </div>
            </button>
          </li>
        ))}
        {list.length === 0 && <li className="px-4 py-8 text-center text-sm text-muted">No sessions yet.</li>}
      </ul>
    </section>
  )
}

function SessionReplay({ session, timeline }) {
  const [revealed, setRevealed] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [openIds, setOpenIds] = useState(() => new Set())
  const autoProcessed = useRef(new Set())
  const bottomRef = useRef(null)
  const timerRef = useRef(null)

  const done = timeline.length > 0 && revealed >= timeline.length

  useEffect(() => {
    if (!playing || done) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const item = timeline[revealed]
    if (!item) return
    timerRef.current = setTimeout(() => setRevealed((n) => n + 1), holdFor(item, reduce))
    return () => clearTimeout(timerRef.current)
  }, [playing, revealed, timeline, done])

  useEffect(() => {
    if (done) setPlaying(false)
  }, [done])

  useEffect(() => {
    const visible = timeline.slice(0, revealed)
    let changed = false
    const next = new Set(openIds)
    for (const item of visible) {
      if (item.kind === 'event' && AUTO_OPEN.includes(item.e.decision) && !autoProcessed.current.has(item.e.event_id)) {
        autoProcessed.current.add(item.e.event_id)
        next.add(item.e.event_id)
        changed = true
      }
    }
    if (changed) setOpenIds(next)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [revealed, timeline])

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    bottomRef.current?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'nearest' })
  }, [revealed])

  const toggle = (id) =>
    setOpenIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  const primary = () => {
    if (done) {
      autoProcessed.current = new Set()
      setOpenIds(new Set())
      setRevealed(0)
      requestAnimationFrame(() => setPlaying(true))
      return
    }
    setPlaying((p) => !p)
  }

  const visible = timeline.slice(0, revealed)
  const evCount = timeline.filter((t) => t.kind === 'event').length
  const blockedCount = timeline.filter((t) => t.kind === 'event' && t.e.decision === 'BLOCK').length

  return (
    <div className="space-y-4">
      <SummaryBar session={session} total={evCount} blocked={blockedCount} />

      <section className="panel" aria-label="Replay">
        <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
          <h2 className="text-sm font-medium">Replay</h2>
          {timeline.length > 0 && (
            <span className="font-mono text-xs text-faint">
              Step {Math.min(revealed, timeline.length)} / {timeline.length}
            </span>
          )}
          <div className="ml-auto flex items-center gap-2">
            {!done && timeline.length > 0 && (
              <button className="btn-ghost" onClick={() => setRevealed(timeline.length)}>
                Show all
              </button>
            )}
            {timeline.length > 0 && (
              <button className="btn-brand" onClick={primary}>
                {done ? (
                  <>
                    <RotateCcw className="h-4 w-4" /> Replay again
                  </>
                ) : playing ? (
                  <>
                    <Pause className="h-4 w-4" /> Pause
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" /> {revealed === 0 ? 'Play' : 'Resume'}
                  </>
                )}
              </button>
            )}
          </div>
        </div>

        <ol className="px-4 py-4">
          {timeline.length === 0 ? (
            <p className="py-10 text-center text-sm text-muted">Nothing recorded for this session yet.</p>
          ) : visible.length === 0 ? (
            <p className="py-10 text-center text-sm text-muted">Press Play to replay this session step by step, like an incident playback.</p>
          ) : (
            <>
              <AnimatePresence initial={false}>
                {visible.map((item, i) => (
                  <TimelineItem
                    key={item.key}
                    item={item}
                    isLast={i === visible.length - 1}
                    open={item.kind === 'event' && openIds.has(item.e.event_id)}
                    onToggle={() => item.kind === 'event' && toggle(item.e.event_id)}
                  />
                ))}
              </AnimatePresence>
              <div ref={bottomRef} />
            </>
          )}
        </ol>
      </section>
    </div>
  )
}

function SummaryBar({ session, total, blocked }) {
  const off = session.guard_enabled === false
  return (
    <div className="panel px-5 py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-xs text-faint">
            {session.started_at ? clock(session.started_at) : ''}
            {session.attachment && ` · ${session.attachment}`}
          </div>
          <h2 className="mt-0.5 text-lg font-medium leading-snug text-fg">{session.prompt || 'Untitled session'}</h2>
        </div>
        <span className={`chip ring-1 ring-inset ${off ? 'bg-block/10 text-block ring-block/30' : 'bg-allow/10 text-allow ring-allow/30'}`}>
          {off ? <ShieldOff className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}
          {off ? 'Guard was off' : 'Guard was on'}
        </span>
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-sm text-muted">
        <span>
          <span className="font-semibold text-fg">{total}</span> tool call{total === 1 ? '' : 's'}
        </span>
        <span>
          <span className={`font-semibold ${blocked > 0 ? 'text-block' : 'text-fg'}`}>{blocked}</span> blocked
        </span>
      </div>
    </div>
  )
}

function TimelineItem({ item, open, onToggle, isLast }) {
  return (
    <motion.li layout="position" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="relative flex gap-3 pb-6 last:pb-0">
      {!isLast && <span className="absolute left-[15px] top-8 bottom-0 w-px bg-line" aria-hidden="true" />}
      <RailDot item={item} />
      <div className="min-w-0 flex-1 pt-1">{item.kind === 'msg' ? <TimelineMessage m={item.m} /> : <TimelineEvent e={item.e} open={open} onToggle={onToggle} />}</div>
    </motion.li>
  )
}

function RailDot({ item }) {
  let color = '#5C5C6B'
  if (item.kind === 'event') color = DECISION_META[item.e.decision]?.color || '#5C5C6B'
  else if (item.m.role === 'guard') color = '#8B5CF6'
  else if (item.m.role === 'system') color = item.m.tone === 'danger' ? '#F2555A' : '#3DD68C'
  return (
    <span className="relative z-10 mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full border border-line bg-surface">
      <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
    </span>
  )
}

function Meta({ time, label }) {
  return (
    <div className="flex items-center gap-2 text-xs text-faint">
      <span className="font-medium text-muted">{label}</span>
      {time && <span>{clock(time)}</span>}
    </div>
  )
}

function TimelineMessage({ m }) {
  const time = m.ts || m.timestamp
  if (m.role === 'user')
    return (
      <div>
        <Meta time={time} label="You" />
        <div className="mt-1 inline-block max-w-[92%] rounded-xl rounded-tl-sm bg-raised px-3 py-2 text-sm text-fg">
          {m.text}
          {m.attachment && (
            <div className="mt-1.5 flex items-center gap-1.5 font-mono text-[11px] text-muted">
              <FileText className="h-3 w-3" /> {m.attachment}
            </div>
          )}
        </div>
      </div>
    )
  if (m.role === 'guard')
    return (
      <div>
        <Meta time={time} label="PEKKA Guard" />
        <div className="mt-1 rounded-lg border border-brand/40 bg-brand/[0.07] px-3 py-2.5">
          <p className="text-sm text-fg">{m.text}</p>
          {m.snippet && <p className="mt-2 rounded border border-dashed border-block/40 bg-block/[0.06] px-2 py-1.5 font-mono text-[12px] text-fg/90">“{m.snippet}”</p>}
        </div>
      </div>
    )
  if (m.role === 'system')
    return (
      <div>
        <Meta time={time} label="Result" />
        <p className={`mt-1 inline-block rounded-lg px-3 py-2 text-sm ${m.tone === 'danger' ? 'bg-block/10 text-block' : 'bg-allow/10 text-allow'}`}>{m.text}</p>
      </div>
    )
  return (
    <div>
      <Meta time={time} label="Agent" />
      <p className="mt-1 max-w-[92%] text-sm leading-relaxed text-fg/90">{m.text}</p>
    </div>
  )
}

function TimelineEvent({ e, open, onToggle }) {
  const tone = e.decision === 'BLOCK' ? 'border-block/40 bg-block/[0.05]' : e.decision === 'ASK' || e.decision === 'PENDING' ? 'border-ask/40 bg-ask/[0.05]' : 'border-line bg-surface'
  return (
    <div className={`rounded-lg border px-3 py-2.5 ${tone}`}>
      <button type="button" onClick={onToggle} className="flex w-full items-center gap-2.5 text-left" aria-expanded={open}>
        <span className="shrink-0 font-mono text-xs text-faint">{clock(e.timestamp)}</span>
        <ToolCall tool={e.tool} args={e.args} className="min-w-0 flex-1 truncate" />
        <DecisionBadge decision={e.decision} guardOff={e.guard_off} />
        <ChevronDown className={`h-4 w-4 shrink-0 text-faint transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      <p className="mt-1.5 text-xs leading-relaxed text-muted">{plainReason(e)}</p>
      {open && (
        <div className="mt-3 space-y-3 border-t border-line/70 pt-3">
          <RiskMeter risk={e.risk} />
          {e.origin && <OriginProof origin={e.origin} />}
          {e.damage_preview && <DamagePreview damage={e.damage_preview} leaked={e.guard_off && ['send_email', 'post_slack'].includes(e.tool)} />}
          <CheckBreakdown checks={e.checks} guardOff={e.guard_off} />
        </div>
      )}
    </div>
  )
}
