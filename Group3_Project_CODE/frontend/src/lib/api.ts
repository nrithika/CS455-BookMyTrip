const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8080'

export function getToken() {
  return sessionStorage.getItem('token') || ''
}

export function setToken(token: string) {
  if (token) sessionStorage.setItem('token', token)
  else sessionStorage.removeItem('token')
}

async function http(path: string, init?: RequestInit) {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init?.headers as Record<string, string> || {}),
  }
  const auth = getToken()
  if (auth) headers['Authorization'] = `Bearer ${auth}`
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export const api = {
  // Auth (customers)
  customerRegisterStart: (email: string) => http('/api/v1/auth/customers/register/start', { method: 'POST', body: JSON.stringify({ email }) }),
  customerRegisterVerify: (email: string, otp: string) => http('/api/v1/auth/customers/register/verify', { method: 'POST', body: JSON.stringify({ email, otp }) }),
  customerRegisterSetPassword: (email: string, registration_token: string, password: string) => http('/api/v1/auth/customers/register/set-password', { method: 'POST', body: JSON.stringify({ email, registration_token, password }) }),
  customerLogin: (username: string, password: string) => fetch(`${API_BASE}/api/v1/auth/customers/login`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ username, password }) }).then(async (r) => { if (!r.ok) throw new Error(await r.text()); return r.json() }),

  // Auth (providers)
  providerLogin: (username: string, password: string) => fetch(`${API_BASE}/api/v1/auth/providers/login`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ username, password }) }).then(async (r) => { if (!r.ok) throw new Error(await r.text()); return r.json() }),
  providerRegisterStart: (email: string) => http('/api/v1/auth/providers/register/start', { method: 'POST', body: JSON.stringify({ email }) }),
  providerRegisterVerify: (email: string, otp: string) => http('/api/v1/auth/providers/register/verify', { method: 'POST', body: JSON.stringify({ email, otp }) }),
  providerRegisterSetPassword: (email: string, registration_token: string, password: string) => http('/api/v1/auth/providers/register/set-password', { method: 'POST', body: JSON.stringify({ email, registration_token, password }) }),
  providerDeleteAccount: () => http('/api/v1/auth/providers/delete', { method: 'DELETE' }),

  // Services
  searchServices: (source: string, destination: string, travel_date: string) => http(`/api/v1/services/search?source=${encodeURIComponent(source)}&destination=${encodeURIComponent(destination)}&travel_date=${encodeURIComponent(travel_date)}`),
  segmentAvailability: (trip_id: string, from_index: number, to_index: number) =>
    http(`/api/v1/services/${encodeURIComponent(trip_id)}/segment-availability?from_index=${encodeURIComponent(String(from_index))}&to_index=${encodeURIComponent(String(to_index))}`),
  browseServices: (limit = 20) => http(`/api/v1/services/browse?limit=${encodeURIComponent(String(limit))}`),
  createService: (payload: any) => http('/api/v1/services/', { method: 'POST', body: JSON.stringify(payload) }),
  providerMetrics: () => http('/api/v1/services/metrics'),
  listMyServices: () => http('/api/v1/services/mine'),
  updateService: (trip_id: string, payload: any) => http(`/api/v1/services/${encodeURIComponent(trip_id)}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteService: (trip_id: string) => http(`/api/v1/services/${encodeURIComponent(trip_id)}`, { method: 'DELETE' }),
  getService: (trip_id: string) => http(`/api/v1/services/${encodeURIComponent(trip_id)}`),
  streamAvailability: (trip_id: string) => new EventSource(`${API_BASE}/api/v1/services/${encodeURIComponent(trip_id)}/availability/stream`, { withCredentials: true } as any),

  // Passengers
  listPassengers: () => http('/api/v1/bookings/passengers'),
  upsertPassenger: (p: any) => http('/api/v1/bookings/passengers', { method: 'POST', body: JSON.stringify(p) }),

  // Booking
  initiateBooking: (payload: any) => http('/api/v1/bookings/initiate', { method: 'POST', body: JSON.stringify(payload) }),
  paymentStart: (booking_id: string) => http('/api/v1/bookings/payment/start', { method: 'POST', body: JSON.stringify({ booking_id }) }),
  paymentVerify: (payment_id: string, otp: string) => http('/api/v1/bookings/payment/verify', { method: 'POST', body: JSON.stringify({ payment_id, otp }) }),
  updateBookingPassengers: (booking_id: string, items: any[]) => http(`/api/v1/bookings/${encodeURIComponent(booking_id)}/passengers`, { method: 'PATCH', body: JSON.stringify({ items }) }),
  cancelBooking: (booking_id: string) => http(`/api/v1/bookings/${encodeURIComponent(booking_id)}/cancel`, { method: 'POST' }),
  changeBooking: (booking_id: string, payload: any) => http(`/api/v1/bookings/${encodeURIComponent(booking_id)}/change`, { method: 'POST', body: JSON.stringify(payload) }),

  // Dashboard
  myBookings: () => http('/api/v1/bookings/dashboard'),
  myTripHistory: (past_only = true) => http(`/api/v1/bookings/history?past_only=${encodeURIComponent(String(past_only))}`),
  downloadTripHistoryCSV: async (category?: 'upcoming' | 'current' | 'completed') => {
    const auth = getToken()
    const urlQ = category ? `?category=${encodeURIComponent(category)}` : ''
    const res = await fetch(`${API_BASE}/api/v1/bookings/history.csv${urlQ}`, { headers: { ...(auth ? { Authorization: `Bearer ${auth}` } : {}) } })
    if (!res.ok) throw new Error(await res.text())
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `trip_history${category ? '_' + category : ''}.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },
  downloadTripHistoryPDF: async (category?: 'upcoming' | 'current' | 'completed') => {
    const auth = getToken()
    const urlQ = category ? `?category=${encodeURIComponent(category)}` : ''
    const res = await fetch(`${API_BASE}/api/v1/bookings/history.pdf${urlQ}`, { headers: { ...(auth ? { Authorization: `Bearer ${auth}` } : {}) } })
    if (!res.ok) throw new Error(await res.text())
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `trip_history${category ? '_' + category : ''}.pdf`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },

  downloadDashboardCSV: async (category?: 'upcoming' | 'current' | 'completed') => {
    const auth = getToken()
    const urlQ = category ? `?category=${encodeURIComponent(category)}` : ''
    const res = await fetch(`${API_BASE}/api/v1/bookings/dashboard.csv${urlQ}`, { headers: { ...(auth ? { Authorization: `Bearer ${auth}` } : {}) } })
    if (!res.ok) throw new Error(await res.text())
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `dashboard${category ? '_' + category : ''}.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },
  downloadDashboardPDF: async (category?: 'upcoming' | 'current' | 'completed') => {
    const auth = getToken()
    const urlQ = category ? `?category=${encodeURIComponent(category)}` : ''
    const res = await fetch(`${API_BASE}/api/v1/bookings/dashboard.pdf${urlQ}`, { headers: { ...(auth ? { Authorization: `Bearer ${auth}` } : {}) } })
    if (!res.ok) throw new Error(await res.text())
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `dashboard${category ? '_' + category : ''}.pdf`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },

  // AI
  aiRecommendations: () => http('/api/v1/ai/recommendations'),
  aiSearchRecommendations: (source: string, destination: string, travel_date: string, optimize: 'balanced' | 'cost' | 'time' | 'popularity' = 'balanced') =>
    http(`/api/v1/ai/recommendations/search?source=${encodeURIComponent(source)}&destination=${encodeURIComponent(destination)}&travel_date=${encodeURIComponent(travel_date)}&optimize=${encodeURIComponent(optimize)}`),
  aiSupport: (message: string) => http('/api/v1/ai/support', { method: 'POST', body: JSON.stringify({ message }) }),
  aiFraudAlerts: () => http('/api/v1/ai/fraud-alerts'),
  aiChat: (message: string, use_web = false, session_id?: string) => http('/api/v1/ai/chat', { method: 'POST', body: JSON.stringify({ message, use_web, session_id }) }),
  aiChatSessions: () => http('/api/v1/ai/chat/sessions'),
  aiCreateChatSession: (title?: string) => http('/api/v1/ai/chat/sessions', { method: 'POST', body: JSON.stringify({ title }) }),
  aiChatSessionMessages: (session_id: string, limit = 200) => http(`/api/v1/ai/chat/sessions/${encodeURIComponent(session_id)}/messages?limit=${encodeURIComponent(String(limit))}`),

  // Provider Profile
  getProviderProfile: () => http('/api/v1/providers/profile'),
  updateProviderProfile: (payload: any) => http('/api/v1/providers/profile', { method: 'PATCH', body: JSON.stringify(payload) }),
  getProviderProfileById: (provider_id: string) => http(`/api/v1/providers/${encodeURIComponent(provider_id)}/profile`),
}

