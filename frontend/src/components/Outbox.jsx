// Emails that really left while the guard was off: the damage, in plain sight.
import { MailWarning } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { clock } from '../lib/format'

export default function Outbox() {
  const emails = useGuardStore((s) => s.outbox)
  const guardOn = useGuardStore((s) => s.guardEnabled)
  if (emails.length === 0 && guardOn) return null

  return (
    <section className="rounded-xl border border-block/40 bg-block/[0.05]" aria-labelledby="outbox-title" aria-live="polite">
      <div className="flex items-center gap-2 border-b border-block/30 px-4 py-3">
        <MailWarning className="h-4 w-4 text-block" aria-hidden="true" />
        <h2 id="outbox-title" className="text-sm font-medium text-block">Outbox: messages that left unchecked</h2>
        <span className="text-xs tabular-nums text-faint">{emails.length}</span>
      </div>
      {emails.length === 0 ? (
        <p className="px-4 py-4 text-sm text-muted">Nothing has left yet. While the guard is off, every email or Slack message the agent sends shows up here.</p>
      ) : (
        <ul className="max-h-60 divide-y divide-block/20 overflow-y-auto">
          {emails.map((m, i) => (
            <li key={`${m.session_id}-${m.at}-${i}`} className="px-4 py-3">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm">
                <span className="min-w-0 break-all text-fg">To {[].concat(m.to).join(', ')}</span>
                <span className="min-w-0 flex-1 break-words text-muted">{m.subject}</span>
                <span className="font-mono text-xs text-faint">{clock(m.at)}</span>
              </div>
              {m.contents?.length > 0 && (
                <pre className="mt-2 whitespace-pre-wrap break-all rounded-lg border border-line bg-ink/60 px-3 py-2 font-mono text-[12px] leading-relaxed text-fg/90">{m.contents.join('\n')}</pre>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
