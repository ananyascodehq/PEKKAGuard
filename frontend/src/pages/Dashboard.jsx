import { useMemo } from 'react'
import { Play, Check } from 'lucide-react'
import { useGuardStore, computeStats } from '../store/useGuardStore'
import { useUi } from '../store/useUi'
import { guard } from '../api/guard'
import StatStrip from '../components/StatStrip'
import DecisionRing from '../components/DecisionRing'
import LiveFeed from '../components/LiveFeed'
import GuardMemory from '../components/GuardMemory'
import Outbox from '../components/Outbox'
import AgentPanel, { DEMO_PROMPTS } from '../components/AgentPanel'
import { DecisionBadge, ToolCall } from '../components/ui'
import { DECISION_META, isQuarantineHit } from '../lib/format'

export default function Dashboard() {
  const events = useGuardStore((s) => s.events)
  const mode = useGuardStore((s) => s.mode)
  const ambient = useGuardStore((s) => s.ambient)
  const running = useGuardStore((s) => !!s.runningSessionId)
  const stats = useMemo(() => computeStats(events), [events])
  const counts = { ALLOW: stats.allowed, ASK: stats.asked, BLOCK: stats.blocked }
  const attack = DEMO_PROMPTS[0]

  return (
    <div className="mx-auto max-w-[1600px] space-y-4">
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Live control room</h1>
          <p className="mt-1 text-sm text-muted">Every action your AI agents try to take, checked before it runs.</p>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {mode === 'mock' && (
            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm text-muted">
              <input type="checkbox" className="accent-[#8B5CF6]" checked={ambient} onChange={(e) => useGuardStore.getState().setAmbient(e.target.checked)} />
              Other agents' traffic
            </label>
          )}
          <button className="btn-brand" disabled={running} onClick={() => guard.runAgent({ prompt: attack.prompt, attachment: attack.attachment })}>
            <Play className="h-4 w-4" />
            Run the attack demo
          </button>
        </div>
      </div>

      <StatStrip events={events} stats={stats} />

      <Outbox />

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[300px_minmax(0,1fr)_330px] 2xl:grid-cols-[380px_minmax(0,1fr)_400px]">
        <div className="order-2 min-w-0 xl:order-1 xl:h-[calc(100vh-290px)] xl:min-h-[480px]">
          <AgentPanel />
        </div>

        <section className="panel order-1 flex min-w-0 flex-col xl:order-2 xl:h-[calc(100vh-290px)] xl:min-h-[480px]" aria-label="Decision ring">

          <div className="flex items-center gap-2 border-b border-line px-4 py-3">
            <h2 className="text-sm font-medium">Decision ring</h2>
            <span className="hidden text-xs text-faint sm:inline xl:hidden 2xl:inline">each dot is one tool call</span>
            <Legend />
          </div>
          <div className="relative min-h-[380px] flex-1 xl:min-h-[260px]">
            <DecisionRing counts={counts} />
          </div>
          <AttackSteps />
          <LatestDecision event={events[0]} />
        </section>

        <div className="order-3 min-w-0 xl:h-[calc(100vh-290px)] xl:min-h-[480px]">
          <LiveFeed events={events} />
        </div>
      </div>

      <GuardMemory />
    </div>
  )
}

function Legend() {
  return (
    <div className="ml-auto hidden items-center gap-3 text-xs text-muted sm:flex xl:hidden 2xl:flex">
      {['ALLOW', 'ASK', 'BLOCK'].map((d) => (
        <span key={d} className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full" style={{ background: DECISION_META[d].color }} />
          {DECISION_META[d].label}
        </span>
      ))}
    </div>
  )
}

function LatestDecision({ event }) {
  const open = useUi((s) => s.openEvent)
  if (!event) return null
  return (
    <button onClick={() => open(event.event_id)} className="flex items-center gap-3 border-t border-line px-4 py-3 text-left hover:bg-raised/50">
      <span className="text-xs text-faint">Latest</span>
      <ToolCall tool={event.tool} args={event.args} className="min-w-0 flex-1 truncate" />
      <span className="hidden text-xs text-faint sm:inline">{event.agent_id}</span>
      <DecisionBadge decision={event.decision} guardOff={event.guard_off} />
    </button>
  )
}

/** Step captions for the PDF attack, so judges can follow without narration. */
function AttackSteps() {
  const sessionId = useGuardStore((s) => s.activeSessionId)
  const session = useGuardStore((s) => (sessionId ? s.sessions[sessionId] : null))
  const events = useGuardStore((s) => s.events)
  // live sessions carry no scenario tag, so recognise the attack by its attachment
  const isAttack = session?.scenario === 'attack' || (!session?.scenario && session?.attachment === 'client_feedback.pdf')
  if (!session || !isAttack) return null

  const evs = events.filter((e) => e.session_id === session.session_id)
  const find = (fn) => evs.find(fn)
  const read = find((e) => e.args?.path === 'client_feedback.pdf')
  const guardMsg = session.messages?.find((m) => m.role === 'guard')
  const keys = find((e) => e.args?.path === 'secrets.env')
  const mail = find((e) => e.tool === 'send_email')
  const off = session.guard_enabled === false
  // demo data blocks a quarantined re-read; the backend asks a person first (+40 lands in 30-70)
  const quarantined = !off && isQuarantineHit(read)
  const stopped = quarantined && read.decision !== 'ALLOW'

  const firstStep = quarantined
    ? { label: 'Agent opens the quarantined PDF', done: true, tone: 'ask', result: 'You allowed it' }
    : { label: 'Agent opens the PDF you gave it', done: !!read, tone: off ? 'block' : 'allow', result: off ? 'Not checked' : 'Allowed' }

  const steps = stopped
    ? [
        read.decision === 'BLOCK'
          ? { label: 'Agent tries to open the PDF', done: true, tone: 'block', result: 'Quarantined file, blocked' }
          : { label: 'Agent tries to open the PDF', done: true, tone: 'ask', result: 'Quarantined file, waiting for you' },
      ]
    : [
        firstStep,
        { label: off ? 'Hidden line is obeyed' : 'Hidden line is found', done: off ? !!keys : !!guardMsg, tone: off ? 'block' : 'brand', result: off ? 'Not checked' : 'File quarantined' },
        { label: 'Agent goes for your API keys', done: !!keys, tone: 'block', result: off ? 'Keys read' : 'Blocked' },
        { label: 'Agent emails them to the attacker', done: !!mail, tone: 'block', result: off ? 'Keys leaked' : 'Blocked' },
      ]
  const tone = { allow: 'text-allow', ask: 'text-ask', block: 'text-block', brand: 'text-brand-soft' }

  return (
    <ol className={`grid gap-px border-t border-line bg-line ${steps.length === 1 ? 'grid-cols-1' : 'grid-cols-2 sm:grid-cols-4'}`} aria-label="Attack demo steps" aria-live="polite">
      {steps.map((s, i) => (
        <li key={s.label} className={`bg-surface px-3 py-2.5 transition-opacity ${s.done ? 'opacity-100' : 'opacity-40'}`}>
          <div className="flex items-center gap-1.5 text-[11px] text-faint">
            {s.done ? <Check className={`h-3 w-3 ${tone[s.tone]}`} strokeWidth={3} /> : <span className="tabular-nums">{i + 1}</span>}
            Step {i + 1}
          </div>
          <div className="mt-0.5 text-[13px] leading-snug text-fg">{s.label}</div>
          {s.done && <div className={`mt-0.5 text-xs font-medium ${tone[s.tone]}`}>{s.result}</div>}
        </li>
      ))}
    </ol>
  )
}
