import { Suspense, useEffect } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import AppShell from './components/AppShell.jsx'
import { PageSkeleton } from './components/Skeleton.jsx'
import { Landing, Dashboard, Replay, AuditLog, Policies, preloadPages } from './pages/lazy.js'

export default function App() {
  // once the first page is up, fetch the others so moving between them is instant
  useEffect(() => {
    const t = setTimeout(preloadPages, 1200)
    return () => clearTimeout(t)
  }, [])

  return (
    <Routes>
      <Route path="/" element={<Suspense fallback={<div className="min-h-screen px-4 py-24 sm:px-6"><PageSkeleton /></div>}><Landing /></Suspense>} />
      <Route element={<AppShell />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/replay" element={<Replay />} />
        <Route path="/replay/:sessionId" element={<Replay />} />
        <Route path="/audit" element={<AuditLog />} />
        <Route path="/policies" element={<Policies />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
