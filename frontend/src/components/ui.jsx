import { DECISION_META, TOOL_META, argSummary } from '../lib/format'

export function Logo({ className = '', withText = true }) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="#15151D" stroke="#2F2F3B" />
        <path d="M16 5.5l8.6 3.4v6.3c0 5.4-3.6 9.6-8.6 11.3-5-1.7-8.6-5.9-8.6-11.3V8.9L16 5.5z" fill="none" stroke="#8B5CF6" strokeWidth="2.1" strokeLinejoin="round" />
        <path d="M11.8 15.2h8.4M13.2 18.8h5.6" stroke="#ECECF1" strokeWidth="1.9" strokeLinecap="round" />
      </svg>
      {withText && <span className="text-[15px] font-semibold tracking-tight">PEKKA Guard</span>}
    </span>
  )
}

export function DecisionBadge({ decision, size = 'sm', guardOff }) {
  const m = DECISION_META[decision] || DECISION_META.ALLOW
  const label = guardOff ? 'Ran unchecked' : m.label
  const pad = size === 'lg' ? 'px-2.5 py-1 text-sm' : 'px-2 py-0.5 text-xs'
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md font-medium ring-1 ring-inset ${pad} ${guardOff ? 'bg-block/10 text-block ring-block/30' : `${m.bg} ${m.text} ${m.ring}`}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${decision === 'PENDING' ? 'animate-pulseDot' : ''}`} style={{ background: guardOff ? '#F2555A' : m.color }} />
      {label}
    </span>
  )
}

export function RiskMeter({ risk = 0, compact = false }) {
  const color = risk >= 71 ? '#F2555A' : risk >= 30 ? '#F5B83D' : '#3DD68C'
  return (
    <div className={compact ? 'w-24' : 'w-full'}>
      {!compact && (
        <div className="mb-1.5 flex items-baseline justify-between text-xs text-muted">
          <span>Risk score</span>
          <span className="font-mono text-sm font-semibold tabular-nums" style={{ color }}>
            {risk}
            <span className="text-faint">/100</span>
          </span>
        </div>
      )}
      <div className="relative h-1.5 overflow-hidden rounded-full bg-raised">
        <div className="absolute inset-y-0 left-[30%] w-px bg-line-strong" />
        <div className="absolute inset-y-0 left-[71%] w-px bg-line-strong" />
        <div className="h-full rounded-full transition-[width] duration-500" style={{ width: `${Math.max(3, risk)}%`, background: color }} />
      </div>
      {!compact && (
        <div className="mt-1 flex justify-between text-[11px] text-faint">
          <span>Allow</span>
          <span className="pl-6">Ask</span>
          <span>Block</span>
        </div>
      )}
    </div>
  )
}

export function ToolCall({ tool, args, className = '' }) {
  return (
    <code className={`font-mono text-[13px] ${className}`}>
      <span className="text-brand-soft">{tool}</span>
      <span className="text-faint">(</span>
      <span className="text-fg">{argSummary(tool, args)}</span>
      <span className="text-faint">)</span>
    </code>
  )
}

export function toolLabel(tool) {
  return TOOL_META[tool]?.label || tool
}

export function Sparkline({ data, color = '#8B5CF6', height = 28 }) {
  const max = Math.max(1, ...data)
  const w = 100
  const step = w / (data.length - 1 || 1)
  const pts = data.map((v, i) => `${(i * step).toFixed(2)},${(height - (v / max) * (height - 3) - 1.5).toFixed(2)}`)
  const id = `sg-${color.replace('#', '')}`
  return (
    <svg viewBox={`0 0 ${w} ${height}`} preserveAspectRatio="none" className="h-7 w-full" aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity="0.28" />
          <stop offset="1" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={`0,${height} ${pts.join(' ')} ${w},${height}`} fill={`url(#${id})`} />
      <polyline points={pts.join(' ')} fill="none" stroke={color} strokeWidth="1.4" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  )
}

export function Dot({ color, pulse }) {
  return <span className={`inline-block h-2 w-2 rounded-full ${pulse ? 'animate-pulseDot' : ''}`} style={{ background: color }} />
}
