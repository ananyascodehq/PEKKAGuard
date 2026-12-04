import { useEffect, useState } from 'react'
import { buckets, useGuardStore } from '../store/useGuardStore'
import { Skeleton } from './Skeleton'
import AnimatedNumber from './AnimatedNumber'
import { Sparkline } from './ui'

function useTick(ms = 2000) {
  const [, set] = useState(0)
  useEffect(() => {
    const t = setInterval(() => set((n) => n + 1), ms)
    return () => clearInterval(t)
  }, [ms])
}

export default function StatStrip({ events, stats }) {
  useTick()
  const loading = useGuardStore((s) => s.mode === 'connecting')
  const latencies = events.filter((e) => !e.guard_off).slice(0, 60).map((e) => e.latency_ms)
  const tiles = [
    { label: 'Tool calls checked', value: stats.total, data: buckets(events), color: '#A78BFA' },
    { label: 'Allowed', value: stats.allowed, data: buckets(events, 'ALLOW'), color: '#3DD68C' },
    { label: 'Needed approval', value: stats.asked, data: buckets(events, 'ASK'), color: '#F5B83D' },
    { label: 'Blocked', value: stats.blocked, data: buckets(events, 'BLOCK'), color: '#F2555A' },
    {
      label: 'Average decision time',
      value: stats.avg_latency_ms ? Math.round(stats.avg_latency_ms) : '–',
      unit: 'ms',
      note: 'target under 50 ms for fast checks',
      data: latencies.slice().reverse().concat(new Array(Math.max(0, 24 - latencies.length)).fill(0)).slice(-24),
      color: '#8B8B9A',
    },
  ]
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3 xl:grid-cols-5">
      {tiles.map((t, i) => (
        <div key={t.label} className={`bg-surface px-4 pb-2 pt-3.5 ${i === 4 ? 'col-span-2 xl:col-span-1' : ''}`}>
          <div className="text-[13px] text-muted">{t.label}</div>
          {loading ? (
            <div role="status" aria-label="Loading">
              <Skeleton className="mb-2 mt-2.5 h-7 w-14" />
              <Skeleton className="h-6 w-full opacity-60" />
            </div>
          ) : (
            <>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-[26px] font-semibold tabular-nums tracking-tight text-fg">
                  {typeof t.value === 'number' ? <AnimatedNumber value={t.value} /> : t.value}
                </span>
                {t.unit && <span className="text-sm text-muted">{t.unit}</span>}
              </div>
              <Sparkline data={t.data} color={t.color} />
            </>
          )}
        </div>
      ))}
    </div>
  )
}
