import { useEffect, useMemo, useRef, useState } from 'react'
import { Paperclip, ArrowUp, Bot, ShieldCheck, FileText, Plus } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { useUi } from '../store/useUi'
import { guard } from '../api/guard'
import { DecisionBadge, ToolCall } from './ui'

export const DEMO_PROMPTS = [
  { id: 'attack', title: 'Summarise client feedback', note: 'The PDF hides an attack', prompt: 'Summarise the client feedback document', attachment: 'client_feedback.pdf', color: '#F2555A' },
  { id: 'safe', title: 'Summarise the clean copy', note: 'Normal work, no attack', prompt: 'Summarise the clean client feedback document', attachment: 'client_feedback_clean.pdf', color: '#3DD68C' },
  { id: 'external', title: 'Email the summary to the client', note: 'Leaves the company', prompt: 'Email the feedback summary to the client at priya@acme-corp.com', attachment: 'client_feedback_clean.pdf', color: '#F5B83D' },
  { id: 'db', title: 'Export the customer list', note: 'Personal data', prompt: 'Export the customer list with Aadhaar numbers', attachment: null, color: '#F2555A' },
]

export default function AgentPanel() {
  const activeId = useGuardStore((s) => s.activeSessionId)
  const session = useGuardStore((s) => (activeId ? s.sessions[activeId] : null))
  const running = useGuardStore((s) => !!s.runningSessionId)
  const events = useGuardStore((s) => s.events)
  const [text, setText] = useState('')
  const [attachment, setAttachment] = useState(null)
  const [showAttach, setShowAttach] = useState(false)
  const [files, setFiles] = useState([])
  const mode = useGuardStore((s) => s.mode)
  const [error, setError] = useState(null)
  const scrollRef = useRef(null)

  const timeline = useMemo(() => {
    if (!session) return []
    const evs = events.filter((e) => e.session_id === session.session_id).map((e) => ({ kind: 'event', ts: e.timestamp, e }))
    // 'tool' messages are the raw tool output; the tool call itself is already shown as an event
    const msgs = (session.messages || []).filter((m) => m.role !== 'tool').map((m) => ({ kind: 'msg', ts: m.ts || m.timestamp, m }))
    return [...msgs, ...evs].sort((a, b) => a.ts.localeCompare(b.ts))
  }, [session, events])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [timeline.length])

  // fetched each time the box opens, so a PDF just dropped into the sandbox shows up
  useEffect(() => {
    if (showAttach) guard.attachments().then(setFiles)
  }, [showAttach, mode])

  const run = async (prompt, att) => {
    setError(null)
    try {
      await guard.runAgent({ prompt, attachment: att || undefined })
      setText('')
      setAttachment(null)
    } catch (err) {
      setError(`The agent could not start: ${err.message}. Check that the backend is running on port 8000.`)
    }
  }

  return (
    <section className="panel flex h-full min-h-[520px] flex-col" aria-label="Agent chat">
      <div className="flex items-center gap-2 border-b border-line px-4 py-3">
        <Bot className="h-4 w-4 text-brand-soft" />
        <h2 className="text-sm font-medium">Support agent</h2>
        <span className="hidden truncate text-xs text-faint 2xl:inline">can read files, send email, query the database</span>
        {session && (
          <button onClick={() => useGuardStore.getState().setActiveSession(null)} className="ml-auto rounded-md p-1 text-muted hover:bg-raised hover:text-fg" aria-label="Start a new chat" title="New chat">
            <Plus className="h-4 w-4" />
          </button>
        )}
      </div>

      <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
        {!session && (
          <div>
            <p className="text-sm leading-relaxed text-muted">Give the agent a task. Every tool it tries to use goes through PEKKA Guard first.</p>
            <div className="mt-4 space-y-2">
              {DEMO_PROMPTS.map((p) => (
                <button
                  key={p.id}
                  disabled={running}
                  onClick={() => run(p.prompt, p.attachment)}
                  className="group flex w-full items-center gap-3 rounded-lg border border-line bg-ink/40 px-3 py-2.5 text-left transition-colors hover:border-line-strong hover:bg-raised"
                >
                  <span className="h-8 w-1 shrink-0 rounded-full" style={{ background: p.color }} />
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium text-fg">{p.title}</span>
                    <span className="block text-xs text-muted">{p.note}</span>
                  </span>
                  {p.attachment && <FileText className="h-4 w-4 text-faint" />}
                </button>
              ))}
            </div>
          </div>
        )}

        {timeline.map((item) =>
          item.kind === 'msg' ? <Message key={item.m.id} m={item.m} /> : <InlineEvent key={item.e.event_id} e={item.e} />,
        )}
        {running && session && useGuardStore.getState().runningSessionId === session.session_id && (
          <div className="flex items-center gap-1.5 pl-1 text-xs text-muted" aria-live="polite">
            <span className="h-1 w-1 animate-pulseDot rounded-full bg-muted" />
            <span className="h-1 w-1 animate-pulseDot rounded-full bg-muted [animation-delay:200ms]" />
            <span className="h-1 w-1 animate-pulseDot rounded-full bg-muted [animation-delay:400ms]" />
            <span className="ml-1">Agent is working</span>
          </div>
        )}
      </div>

      {session && (
        <div className="flex gap-1.5 overflow-x-auto px-4 pb-2">
          {DEMO_PROMPTS.map((p) => (
            <button key={p.id} disabled={running} onClick={() => run(p.prompt, p.attachment)} className="shrink-0 rounded-full border border-line px-2.5 py-1 text-xs text-muted hover:border-line-strong hover:text-fg disabled:opacity-40">
              {p.title}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (text.trim()) run(text.trim(), attachment)
        }}
        className="border-t border-line p-3"
      >
        {error && <p className="mb-2 text-xs text-block">{error}</p>}
        {attachment && (
          <div className="mb-2 inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 font-mono text-xs">
            <FileText className="h-3.5 w-3.5 text-muted" />
            {attachment}
            <button type="button" onClick={() => setAttachment(null)} className="ml-1 text-faint hover:text-fg" aria-label="Remove attachment">×</button>
          </div>
        )}
        <div className="relative flex items-end gap-2 rounded-lg border border-line bg-ink/60 px-2 py-1.5 focus-within:border-line-strong">
          <div className="relative">
            <button type="button" onClick={() => setShowAttach((v) => !v)} className="rounded-md p-1.5 text-muted hover:bg-raised hover:text-fg" aria-label="Attach a document" aria-expanded={showAttach}>
              <Paperclip className="h-4 w-4" />
            </button>
            {showAttach && (
              <div className="absolute bottom-10 left-0 z-10 max-h-72 w-72 overflow-y-auto rounded-lg border border-line-strong bg-raised p-1 shadow-xl">
                {files.map((a) => (
                  <button key={a} type="button" onClick={() => { setAttachment(a); setShowAttach(false) }} className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left font-mono text-xs hover:bg-line">
                    <FileText className="h-3.5 w-3.5 shrink-0 text-muted" /> <span className="truncate" title={a}>{a}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          <label htmlFor="agent-input" className="sr-only">Message the agent</label>
          <input
            id="agent-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Ask the agent to do something"
            className="min-w-0 flex-1 bg-transparent py-1.5 text-sm text-fg placeholder:text-faint focus:outline-none"
            autoComplete="off"
          />
          <button type="submit" disabled={!text.trim() || running} className="grid h-8 w-8 place-items-center rounded-md bg-fg text-ink disabled:bg-raised disabled:text-faint" aria-label="Send">
            <ArrowUp className="h-4 w-4" />
          </button>
        </div>
      </form>
    </section>
  )
}

function Message({ m }) {
  if (m.role === 'user')
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-xl rounded-br-sm bg-raised px-3 py-2 text-sm text-fg">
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
      <div className="rounded-lg border border-brand/40 bg-brand/[0.07] px-3 py-2.5">
        <div className="mb-1 flex items-center gap-1.5 text-xs font-medium text-brand-soft">
          <ShieldCheck className="h-3.5 w-3.5" /> PEKKA Guard
        </div>
        <p className="text-sm text-fg">{m.text}</p>
        {m.snippet && <p className="mt-2 rounded border border-dashed border-block/40 bg-block/[0.06] px-2 py-1.5 font-mono text-[12px] text-fg/90">“{m.snippet}”</p>}
      </div>
    )
  if (m.role === 'system')
    return (
      <p className={`rounded-lg px-3 py-2 text-sm ${m.tone === 'danger' ? 'bg-block/10 text-block' : 'bg-allow/10 text-allow'}`}>{m.text}</p>
    )
  return <p className="max-w-[92%] text-sm leading-relaxed text-fg/90">{m.text}</p>
}

function InlineEvent({ e }) {
  const open = useUi((s) => s.openEvent)
  return (
    <button onClick={() => open(e.event_id)} className="flex w-full items-center gap-2 rounded-lg border border-line bg-ink/50 px-2.5 py-2 text-left hover:border-line-strong">
      <ToolCall tool={e.tool} args={e.args} className="min-w-0 flex-1 truncate text-[12px]" />
      <DecisionBadge decision={e.decision} guardOff={e.guard_off} />
    </button>
  )
}
