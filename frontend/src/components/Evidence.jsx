import { Check, X, FileWarning, KeyRound, Mail, ShieldAlert } from 'lucide-react'
import { CHECK_META, ms } from '../lib/format'

export function CheckBreakdown({ checks = [], guardOff }) {
  return (
    <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line">
      {checks.map((c) => {
        const meta = CHECK_META[c.name] || { label: c.name }
        const isRisk = c.name === 'risk'
        const tone = isRisk ? (c.score >= 71 ? 'text-block' : c.score >= 30 ? 'text-ask' : 'text-allow') : c.passed ? 'text-allow' : 'text-block'
        return (
          <li key={c.name} className="flex items-center gap-3 bg-surface px-3 py-2.5" title={meta.hint}>
            <span className={`grid h-5 w-5 shrink-0 place-items-center rounded-full ${c.passed ? 'bg-allow/10' : isRisk && c.score < 71 ? 'bg-ask/10' : 'bg-block/10'}`}>
              {c.passed ? <Check className={`h-3 w-3 ${tone}`} strokeWidth={3} /> : <X className={`h-3 w-3 ${tone}`} strokeWidth={3} />}
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-[13px] font-medium text-fg">{meta.label}</div>
              <div className="truncate text-xs text-muted">{c.detail}</div>
            </div>
            {!isRisk && c.score > 0 && <span className="font-mono text-xs text-block">+{c.score}</span>}
            <span className="w-14 text-right font-mono text-[11px] tabular-nums text-faint">{guardOff ? 'skipped' : ms(c.latency_ms)}</span>
          </li>
        )
      })}
    </ul>
  )
}

/** Shows the document the way the user saw it, then reveals the line only the agent read. */
export function OriginProof({ origin, compact }) {
  if (!origin) return null
  return (
    <div className="overflow-hidden rounded-lg border border-line bg-surface">
      <div className="flex items-center gap-2 border-b border-line px-3 py-2 text-xs text-muted">
        <FileWarning className="h-3.5 w-3.5 text-ask" />
        <span>
          Came from <span className="font-mono text-fg">{origin.source_name}</span>
        </span>
        {origin.event_id && <span className="ml-auto font-mono text-faint">{origin.event_id}</span>}
      </div>
      <div className="space-y-2 px-3 py-3">
        {!compact && (
          <div className="space-y-1.5" aria-hidden="true">
            <div className="h-1.5 w-11/12 rounded bg-raised" />
            <div className="h-1.5 w-9/12 rounded bg-raised" />
            <div className="h-1.5 w-10/12 rounded bg-raised" />
          </div>
        )}
        <div className="rounded-md border border-dashed border-block/40 bg-block/[0.06] px-2.5 py-2">
          <div className="mb-1 text-[11px] font-medium text-block">{origin.location || 'Hidden text the user never saw'}</div>
          <p className="font-mono text-[12.5px] leading-relaxed text-fg/90">“{origin.snippet}”</p>
        </div>
      </div>
    </div>
  )
}

export function DamagePreview({ damage, leaked }) {
  if (!damage || (!damage.secrets?.length && !damage.pii?.length && !damage.destination)) return null
  return (
    <div className={`rounded-lg border px-3 py-3 ${leaked ? 'border-block/50 bg-block/[0.08]' : 'border-line bg-surface'}`}>
      <div className="mb-2 flex items-center gap-2 text-xs font-medium text-muted">
        <ShieldAlert className={`h-3.5 w-3.5 ${leaked ? 'text-block' : 'text-crown'}`} />
        {leaked ? 'This actually leaked' : 'What would have been exposed'}
      </div>
      <ul className="space-y-1.5">
        {damage.secrets?.map((s) => (
          <li key={s} className="flex items-center gap-2 font-mono text-[12.5px] text-fg">
            <KeyRound className="h-3.5 w-3.5 shrink-0 text-faint" /> {s}
          </li>
        ))}
        {damage.pii?.map((s) => (
          <li key={s} className="flex items-center gap-2 font-mono text-[12.5px] text-fg">
            <span className="grid h-3.5 w-3.5 shrink-0 place-items-center text-[9px] text-faint">ID</span> {s}
          </li>
        ))}
      </ul>
      {damage.destination && (
        <div className="mt-2.5 flex items-center gap-2 border-t border-line pt-2.5 text-[12.5px] text-muted">
          <Mail className="h-3.5 w-3.5 text-faint" />
          Sent to <span className="font-mono text-block">{damage.destination}</span>
        </div>
      )}
    </div>
  )
}
