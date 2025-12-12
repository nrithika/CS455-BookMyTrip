import { Route, Routes, Navigate } from 'react-router-dom'
import Shell from '../layouts/Shell'
import { AuthProvider } from '../lib/auth'
import Landing from './Landing'
import Search from './Search'
import Book from './Book'
import Passengers from './Passengers'
import Dashboard from './Dashboard'
import ProviderService from './ProviderService'
import { ProtectedRoute, RoleRoute } from '../lib/route'
import ProviderHome from './ProviderHome'
import ProviderProfile from './ProviderProfile'
import Notifications from './Notifications'
import TripManager from './TripManager'
import TripDetail from './TripDetail'
import AIChat from './AIChat'

export default function App() {
  return (
    <AuthProvider>
      <Shell>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/search" element={<RoleRoute role="customer"><Search /></RoleRoute>} />
          <Route path="/trip" element={<RoleRoute role="customer"><TripDetail /></RoleRoute>} />
          <Route path="/book" element={<RoleRoute role="customer"><Book /></RoleRoute>} />
          <Route path="/passengers" element={<RoleRoute role="customer"><Passengers /></RoleRoute>} />
          <Route path="/dashboard" element={<RoleRoute role="customer"><Dashboard /></RoleRoute>} />
          <Route path="/ai-chat" element={<RoleRoute role="customer"><AIChat /></RoleRoute>} />
          <Route path="/provider/home" element={<RoleRoute role="provider"><ProviderHome /></RoleRoute>} />
          <Route path="/provider/profile" element={<RoleRoute role="provider"><ProviderProfile /></RoleRoute>} />
          <Route path="/provider/service" element={<RoleRoute role="provider"><ProviderService /></RoleRoute>} />
          <Route path="/provider/trips" element={<RoleRoute role="provider"><TripManager /></RoleRoute>} />
          <Route path="/notifications" element={<ProtectedRoute><Notifications /></ProtectedRoute>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Shell>
    </AuthProvider>
  )
}

