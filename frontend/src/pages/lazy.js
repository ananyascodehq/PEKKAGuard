// Each page is its own chunk, so the first paint only loads what it shows.
import { lazy } from 'react'

const load = {
  Landing: () => import('./Landing.jsx'),
  Dashboard: () => import('./Dashboard.jsx'),
  Replay: () => import('./Replay.jsx'),
  AuditLog: () => import('./AuditLog.jsx'),
  Policies: () => import('./Policies.jsx'),
}

export const Landing = lazy(load.Landing)
export const Dashboard = lazy(load.Dashboard)
export const Replay = lazy(load.Replay)
export const AuditLog = lazy(load.AuditLog)
export const Policies = lazy(load.Policies)

export const preloadPages = () => Object.values(load).forEach((fetchPage) => fetchPage().catch(() => {}))
