import { Suspense, useEffect } from 'react'
import { NavLink, Outlet, Link, useLocation } from 'react-router-dom'
import { PageSkeleton, Skeleton } from './Skeleton'
import { LayoutDashboard, History, ScrollText, ShieldOff, ShieldCheck, Users } from 'lucide-react'
import { Logo } from './ui'
import { useGuardStore } from '../store/useGuardStore'
import { initData, guard } from '../api/guard'
import ApprovalModal from './ApprovalModal'
import EventDrawer from './EventDrawer'

const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/replay', label: 'Attack replay', icon: History },
  { to: '/audit', label: 'Audit log', icon: ScrollText },
  { to: '/policies', label: 'Policies', icon: Users },
]

export default function AppShell() {
  const mode = useGuardStore((s) => s.mode)
  const connected = useGuardStore((s) => s.connected)
  const guardEnabled = useGuardStore((s) => s.guardEnabled)
  const pending = useGuardStore((s) => s.pendingIds.length)
  // first part of the path: switching replay sessions is not a new page
  const page = useLocation().pathname.split('/')[1]

  useEffect(() => {
    initData()
  }, [])

  return (
    <div className="min-h-screen bg-ink lg:grid lg:grid-cols-[232px_1fr]">
      {/* sidebar */}
      <aside className="sticky top-0 z-30 flex items-center gap-4 border-b border-line bg-ink/90 px-4 py-3 backdrop-blur lg:h-screen lg:flex-col lg:items-stretch lg:gap-0 lg:border-b-0 lg:border-r lg:px-3 lg:py-5">
        <Link to="/" className="lg:mb-7 lg:px-2" aria-label="PEKKA Guard home">
          <Logo />
        </Link>
        <nav className="flex flex-1 gap-1 overflow-x-auto lg:flex-none lg:flex-col">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              aria-label={label}
              className={({ isActive }) =>
                `flex shrink-0 items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors ${isActive ? 'bg-raised text-fg' : 'text-muted hover:bg-raised/60 hover:text-fg'}`
              }
            >
              <Icon className="h-4 w-4" />
              <span className="hidden sm:inline">{label}</span>
              {to === '/dashboard' && pending > 0 && <span className="ml-auto rounded bg-ask/15 px-1.5 text-[11px] font-medium text-ask">{pending}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="hidden lg:mt-auto lg:block">
          <ConnectionCard mode={mode} connected={connected} />
        </div>
      </aside>

      <div className="min-w-0">
        <header className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3 sm:px-6">
          <div className="lg:hidden">
            <ConnectionPill mode={mode} connected={connected} />
          </div>
          <div className="ml-auto flex items-center gap-3">
            {/* never show a guard state before the real one is known */}
            {mode === 'connecting' ? <Skeleton className="h-[34px] w-36 rounded-lg" /> : <GuardToggle enabled={guardEnabled} />}
          </div>
        </header>
        {!guardEnabled && (
          <div className="flex items-center gap-2 border-b border-block/30 bg-block/10 px-4 py-2 text-sm text-block sm:px-6">
            <ShieldOff className="h-4 w-4" />
            Guard is off. The agent's actions run with no checks. Turn it back on to see the difference.
          </div>
        )}
        <main className="px-4 py-5 sm:px-6">
          <div key={page} className="page-enter">
            <Suspense fallback={<PageSkeleton />}>
              <Outlet />
            </Suspense>
          </div>
        </main>
      </div>

      <ApprovalModal />
      <EventDrawer />
    </div>
  )
}

function GuardToggle({ enabled }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={enabled}
      onClick={() => guard.setGuardEnabled(!enabled)}
      className={`group inline-flex items-center gap-2.5 rounded-lg border px-3 py-1.5 text-sm transition-colors ${enabled ? 'border-line hover:border-line-strong' : 'border-block/40 bg-block/10'}`}
    >
      {enabled ? <ShieldCheck className="h-4 w-4 text-allow" /> : <ShieldOff className="h-4 w-4 text-block" />}
      <span className="font-medium">{enabled ? 'Guard on' : 'Guard off'}</span>
      <span className={`relative h-5 w-9 shrink-0 rounded-full transition-colors ${enabled ? 'bg-allow/80' : 'bg-line-strong'}`}>
        <span className={`absolute left-0 top-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform ${enabled ? 'translate-x-[18px]' : 'translate-x-0.5'}`} />
      </span>
    </button>
  )
}

function ConnectionPill({ mode, connected }) {
  const live = mode === 'live'
  const color = mode === 'connecting' ? '#8B8B9A' : live ? (connected ? '#3DD68C' : '#F5B83D') : '#A78BFA'
  const text = mode === 'connecting' ? 'Connecting' : live ? (connected ? 'Live backend' : 'Reconnecting') : 'Demo data'
  return (
    <span className="inline-flex items-center gap-2 rounded-md border border-line px-2 py-1 text-xs text-muted">
      <span className="h-1.5 w-1.5 animate-pulseDot rounded-full" style={{ background: color }} />
      {text}
    </span>
  )
}

function ConnectionCard({ mode, connected }) {
  return (
    <div className="rounded-lg border border-line p-3 text-xs text-muted">
      <ConnectionPill mode={mode} connected={connected} />
      {mode === 'connecting' ? (
        <div className="mt-3 space-y-2">
          <Skeleton className="h-2.5 w-full" />
          <Skeleton className="h-2.5 w-2/3" />
        </div>
      ) : (
      <p className="mt-2 leading-relaxed">
        {mode === 'live'
          ? 'Connected to the guard proxy. Every event here is real.'
          : 'Backend not reachable, so this runs on built-in demo data. Same screens, same flow.'}
      </p>
      )}
    </div>
  )
}
