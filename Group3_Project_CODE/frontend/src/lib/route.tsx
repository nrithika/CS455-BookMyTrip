import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './auth'

export function ProtectedRoute({ children }: { children: JSX.Element }) {
  const { token } = useAuth()
  const location = useLocation()
  if (!token) return <Navigate to={`/?next=${encodeURIComponent(location.pathname + location.search)}`} replace />
  return children
}

export function RoleRoute({ children, role }: { children: JSX.Element, role: 'customer' | 'provider' }) {
  const { token, role: current } = useAuth()
  const location = useLocation()
  if (!token) return <Navigate to={`/?next=${encodeURIComponent(location.pathname + location.search)}`} replace />
  if (current !== role) return <Navigate to={`/?next=${encodeURIComponent(location.pathname + location.search)}`} replace />
  return children
}

