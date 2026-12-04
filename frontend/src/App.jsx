import { Routes, Route, Navigate } from 'react-router-dom'
import Landing from './pages/Landing.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Replay from './pages/Replay.jsx'
import AuditLog from './pages/AuditLog.jsx'
import Policies from './pages/Policies.jsx'
import AppShell from './components/AppShell.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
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
