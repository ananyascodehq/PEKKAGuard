import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { useGuardStore } from '../store/useGuardStore'
import { guard } from '../api/guard'
import { toolLabel } from '../components/ui'

const RULES = [
  { key: 'tools', label: 'Tools it may use', format: toolLabel },
  { key: 'read_paths', label: 'Files it may read', any: 'Any file' },
  { key: 'deny_paths', label: 'Files it may never read', denied: true },
  { key: 'email_domains', label: 'Email domains it may write to', any: 'Any domain' },
  { key: 'db_tables', label: 'Database tables it may query', any: 'Any table' },
]

export default function Policies() {
  const mode = useGuardStore((s) => s.mode)
  const [state, setState] = useState({ status: 'loading' })

  const load = () => {
    setState({ status: 'loading' })
    guard
      .policies()
      .then((roles) => setState({ status: 'ready', roles }))
      .catch((err) => setState({ status: 'error', message: err.message }))
  }

  useEffect(() => {
    if (mode !== 'connecting') load()
  }, [mode])

  return (
    <div className="mx-auto max-w-[1100px] space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Policies</h1>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          What each role's agent may touch. This view is read-only: rules live in <code className="font-mono text-[13px] text-fg">backend/policies/roles.yaml</code>.
        </p>
      </div>

      {state.status === 'loading' && (
        <div className="panel flex items-center gap-2 px-4 py-3.5 text-sm text-muted">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading the rules
        </div>
      )}

      {state.status === 'error' && (
        <div className="panel flex flex-wrap items-center gap-3 px-4 py-3.5 text-sm" role="alert">
          <span className="min-w-0 break-words text-block">Could not load the rules: {state.message}</span>
          <button className="btn-ghost ml-auto" onClick={load}>Try again</button>
        </div>
      )}

      {state.status === 'ready' && (
        <div className="grid gap-4 md:grid-cols-2">
          {Object.entries(state.roles || {}).map(([role, rules]) => (
            <section key={role} className="panel min-w-0" aria-labelledby={`role-${role}`}>
              <h2 id={`role-${role}`} className="border-b border-line px-4 py-3 text-sm font-medium capitalize">{role}</h2>
              <dl className="space-y-4 p-4">
                {RULES.filter((r) => rules?.[r.key]?.length).map((r) => (
                  <div key={r.key}>
                    <dt className="text-xs text-faint">{r.label}</dt>
                    <dd className="mt-1.5 flex flex-wrap gap-1.5">
                      {rules[r.key].map((v) => (
                        <span key={v} className={`chip break-all ring-1 ring-inset ${r.denied ? 'bg-block/10 text-block ring-block/30' : 'bg-ink/60 text-fg ring-line'}`}>
                          {v === '*' && r.any ? r.any : r.format ? r.format(v) : <span className="font-mono">{v}</span>}
                        </span>
                      ))}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      )}
    </div>
  )
}
