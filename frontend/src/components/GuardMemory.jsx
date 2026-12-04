// Dashboard footer: what the guard remembers (source quarantine) and, with a live
// backend, how it did in the last evaluation run.
import { useEffect, useState } from 'react'
import { ShieldAlert, ExternalLink } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { api } from '../api/client'
import { API_URL } from '../lib/config'
import { timeAgo } from '../lib/format'
import { Skeleton, SkeletonRows } from './Skeleton'

export default function GuardMemory() {
  const live = useGuardStore((s) => s.mode === 'live')
  return (
    <div className={`grid gap-4 ${live ? 'lg:grid-cols-[minmax(0,1fr)_330px]' : ''}`}>
      <Quarantine />
      {live && <Evaluation />}
    </div>
  )
}

function Quarantine() {
  const entries = useGuardStore((s) => s.quarantine)
  const loading = useGuardStore((s) => s.mode === 'connecting')
  return (
    <section className="panel min-w-0" aria-labelledby="quarantine-title">
      <div className="flex items-center gap-2 border-b border-line px-4 py-3">
        <h2 id="quarantine-title" className="text-sm font-medium">Quarantined sources</h2>
        <span className="text-xs tabular-nums text-faint">{entries.length}</span>
      </div>
      {loading ? (
        <SkeletonRows rows={2} />
      ) : entries.length === 0 ? (
        <p className="px-4 py-5 text-sm text-muted">Nothing yet. A document or domain that carries a hidden instruction is remembered here.</p>
      ) : (
        <ul className="max-h-64 divide-y divide-line/60 overflow-y-auto">
          {entries.map((q) => (
            <li key={q.hash} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5">
              <ShieldAlert className="h-4 w-4 shrink-0 text-ask" aria-hidden="true" />
              <span className="min-w-0 break-all font-mono text-[13px] text-fg">{q.source_name}</span>
              <span className="min-w-0 flex-1 text-[13px] text-muted">{q.reason}</span>
              <span className="text-xs text-faint">{timeAgo(q.flagged_at)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Evaluation() {
  const [pct, setPct] = useState(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    api.stats().then((s) => setPct(s?.attacks_blocked_pct ?? 0)).catch(() => setFailed(true))
  }, [])

  return (
    <section className="panel flex flex-col px-4 py-3" aria-labelledby="eval-title">
      <h2 id="eval-title" className="text-sm font-medium">Last evaluation run</h2>
      {pct ? (
        <p className="mt-2">
          <span className="text-[26px] font-semibold tabular-nums tracking-tight">{Math.round(pct * 10) / 10}%</span>
          <span className="ml-2 text-sm text-muted">of test attacks caught</span>
        </p>
      ) : (
        <div className="mt-2 text-sm text-muted">
          {pct === null ? (failed ? 'Not available.' : <Skeleton className="h-8 w-40" />) : <>No result yet. Run <code className="font-mono text-[13px] text-fg">python scripts/run_eval.py</code> in backend.</>}
        </div>
      )}
      <a href={`${API_URL}/eval`} target="_blank" rel="noreferrer" className="btn-ghost mt-3 self-start">
        <ExternalLink className="h-4 w-4" />
        Open the full report
      </a>
    </section>
  )
}
