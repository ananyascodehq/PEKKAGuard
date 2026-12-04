import { useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { DECISION_META, argSummary, clock } from '../lib/format'
import { useUi } from '../store/useUi'
import { useGuardStore } from '../store/useGuardStore'
import { SkeletonRows } from './Skeleton'

const FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'BLOCK', label: 'Blocked' },
  { id: 'ASK', label: 'Approval' },
  { id: 'ALLOW', label: 'Allowed' },
]

export default function LiveFeed({ events }) {
  const [filter, setFilter] = useState('all')
  const open = useUi((s) => s.openEvent)
  const loading = useGuardStore((s) => s.mode === 'connecting')
  const list = useMemo(
    () =>
      events
        .filter((e) => filter === 'all' || e.decision === filter || (filter === 'ASK' && e.decision === 'PENDING'))
        .slice(0, 60),
    [events, filter],
  )

  return (
    <section className="panel flex h-full min-h-[420px] flex-col" aria-label="Live event feed">
      <div className="flex items-center gap-2 border-b border-line px-4 py-3">
        <h2 className="whitespace-nowrap text-sm font-medium">Live feed</h2>
        <span className="h-1.5 w-1.5 shrink-0 animate-pulseDot rounded-full bg-allow" aria-hidden="true" />
        <div className="ml-auto flex shrink-0 gap-0.5 rounded-lg bg-ink p-0.5" role="tablist" aria-label="Filter events">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              role="tab"
              aria-selected={filter === f.id}
              onClick={() => setFilter(f.id)}
              className={`rounded-md px-2 py-1 text-xs transition-colors ${filter === f.id ? 'bg-raised text-fg' : 'text-muted hover:text-fg'}`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>
      {loading && <SkeletonRows rows={7} className="flex-1 overflow-hidden" />}
      <ol className={`flex-1 overflow-y-auto font-mono text-[12px] ${loading ? 'hidden' : ''}`}>
        <AnimatePresence initial={false}>
          {list.map((e) => {
            const m = DECISION_META[e.decision] || DECISION_META.ALLOW
            const color = e.guard_off ? '#F2555A' : m.color
            return (
              <motion.li
                key={e.event_id}
                layout="position"
                initial={{ opacity: 0, backgroundColor: 'rgba(139,92,246,0.12)' }}
                animate={{ opacity: 1, backgroundColor: 'rgba(0,0,0,0)' }}
                transition={{ duration: 0.6 }}
              >
                <button
                  onClick={() => open(e.event_id)}
                  className="group flex w-full items-start gap-2.5 border-b border-line/60 px-4 py-2 text-left hover:bg-raised/60"
                >
                  <span className="mt-[5px] h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: color }} />
                  <span className="w-[58px] shrink-0 tabular-nums text-faint">{clock(e.timestamp)}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">
                      <span className="text-muted">{e.agent_id} </span>
                      <span className="text-brand-soft">{e.tool}</span>
                      <span className="text-fg"> {argSummary(e.tool, e.args)}</span>
                    </span>
                    {e.decision !== 'ALLOW' && (
                      <span className="mt-0.5 block truncate font-sans text-[12px]" style={{ color }}>
                        {e.guard_off ? 'Ran unchecked' : m.label}: <span className="text-muted">{e.reasons?.[0]}</span>
                      </span>
                    )}
                  </span>
                  <span className="shrink-0 tabular-nums text-faint">{e.guard_off ? '--' : `${Math.round(e.latency_ms)}ms`}</span>
                </button>
              </motion.li>
            )
          })}
        </AnimatePresence>
        {list.length === 0 && <li className="px-4 py-10 text-center font-sans text-sm text-muted">Nothing here yet. Run the attack demo to see a block.</li>}
      </ol>
    </section>
  )
}
