import React, { useEffect, useMemo, useState } from 'react'
import type { Theme } from '@mui/material/styles'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import {
  Avatar,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  DialogActions,
  Divider,
  Grid,
  Stack,
  Tooltip,
  Typography,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Tabs,
  Tab,
  CardActions,
  Alert,
} from '@mui/material'
import type { SelectChangeEvent } from '@mui/material/Select'
import TrendingUpIcon from '@mui/icons-material/TrendingUp'
import AssignmentTurnedInIcon from '@mui/icons-material/AssignmentTurnedIn'
import PaymentsIcon from '@mui/icons-material/Payments'
import CancelPresentationIcon from '@mui/icons-material/CancelPresentation'
import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import SwapHorizIcon from '@mui/icons-material/SwapHoriz'
import PageHeader from '../components/PageHeader'
import SeatGrid from '../components/SeatGrid'

type DashboardPassengerItem = {
  seat_no: string
  name: string
  age?: number
  gender?: string
  nationality?: string
  id_doc?: string
  fare_amount: number
}

type DashboardBooking = {
  booking_id: string
  ref: string
  state: string
  total_amount: number
  penalty_amount?: number | null
  created_at: string
  trip_id: string
  mode: string
  origin: string
  destination: string
  depart_at: string
  arrive_at: string
  payment_state?: string | null
  payment_amount?: number | null
  refund_amount?: number | null
  items: DashboardPassengerItem[]
}

export default function Dashboard() {
  const navigate = useNavigate()
  const [bookings, setBookings] = useState<DashboardBooking[]>([])
  const [selected, setSelected] = useState<DashboardBooking | null>(null)
  const [error, setError] = useState<string>('')
  const [editOpen, setEditOpen] = useState<boolean>(false)
  const [canceling, setCanceling] = useState<boolean>(false)
  const [activeTab, setActiveTab] = useState<number>(0) // 0: current, 1: upcoming, 2: completed
  type PassengerProfile = { id: number; name: string; age?: number; gender?: string; nationality?: string; id_doc?: string }
  const [passengerProfiles, setPassengerProfiles] = useState<PassengerProfile[]>([])
  type EditAssignment = { mode: 'profile' | 'custom'; passenger_profile_id?: number | string; name?: string; age?: number | string; gender?: string; nationality?: string; id_doc?: string }
  const [editAssignments, setEditAssignments] = useState<Record<string, EditAssignment>>({})
  const [saving, setSaving] = useState<boolean>(false)
  // AI: recommendations and support chat
  type RecItem = { trip_id: string; mode: string; origin: string; destination: string; depart_at: string; arrive_at?: string; score: number }
  const [recs, setRecs] = useState<{ items: RecItem[] } | null>(null)
  const [supportMsg, setSupportMsg] = useState<string>('')
  const [supportReply, setSupportReply] = useState<string>('')
  const [editError, setEditError] = useState<string>('')
  // Change booking state
  const [changeOpen, setChangeOpen] = useState<boolean>(false)
  const [changeSearchSource, setChangeSearchSource] = useState<string>('')
  const [changeSearchDest, setChangeSearchDest] = useState<string>('')
  const [changeSearchDate, setChangeSearchDate] = useState<string>('')
  const [changeSearchResults, setChangeSearchResults] = useState<any[]>([])
  const [changeSelectedTrip, setChangeSelectedTrip] = useState<any | null>(null)
  const [changeSelectedSeats, setChangeSelectedSeats] = useState<string[]>([])
  const [changeFromIndex, setChangeFromIndex] = useState<number>(0)
  const [changeToIndex, setChangeToIndex] = useState<number>(0)
  const [changeSegmentUnavailable, setChangeSegmentUnavailable] = useState<string[]>([])
  const [changeSegmentPrice, setChangeSegmentPrice] = useState<number | null>(null)
  const [changeAssignments, setChangeAssignments] = useState<Record<string, any>>({})
  const [changeAssignOpen, setChangeAssignOpen] = useState<boolean>(false)
  const [changing, setChanging] = useState<boolean>(false)
  const [changeError, setChangeError] = useState<string>('')

  const load = async () => {
    setError('')
    try {
      const res = await api.myBookings()
      setBookings(res)
    } catch (e: any) {
      setError(e?.message || 'Failed to load bookings')
      setBookings([])
    }
  }

  useEffect(() => { load() }, [])
  useEffect(() => {
    const loadAI = async () => {
      try { setRecs(await api.aiRecommendations()) } catch {}
    }
    loadAI()
  }, [])
  useEffect(() => {
    const onVis = () => { if (!document.hidden) load() }
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [])

  // Initialize edit state when opening the edit dialog
  useEffect(() => {
    const init = async () => {
      if (editOpen && selected) {
        setEditError('')
        try {
          const ppl = await api.listPassengers().catch(() => [])
          setPassengerProfiles(ppl || [])
        } catch {
          setPassengerProfiles([])
        }
        const next: Record<string, EditAssignment> = {}
        selected.items.forEach((i: DashboardPassengerItem) => {
          next[i.seat_no] = {
            mode: 'custom',
            name: i.name || '',
            age: i.age || '',
            gender: i.gender || '',
            nationality: i.nationality || '',
            id_doc: i.id_doc || '',
          }
        })
        setEditAssignments(next)
      }
    }
    init()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editOpen])

  const now = new Date()
  const upcoming = useMemo(() => bookings.filter((b: DashboardBooking) => !!b.depart_at && b.state !== 'cancelled' && new Date(b.depart_at) > now), [bookings])
  const current = useMemo(() => bookings.filter((b: DashboardBooking) => !!b.depart_at && !!b.arrive_at && b.state !== 'cancelled' && new Date(b.depart_at) <= now && new Date(b.arrive_at) >= now), [bookings])
  const completed = useMemo(() => bookings.filter((b: DashboardBooking) => !!b.arrive_at && new Date(b.arrive_at) < now), [bookings])

  const metrics = useMemo(() => {
    const totalBookings = bookings.length
    const upcomingCount = upcoming.length
    const cancelledCount = bookings.filter((b: DashboardBooking) => b.state === 'cancelled').length
    const totalSpent = bookings
      .filter((b: DashboardBooking) => b.state === 'confirmed' || b.payment_state === 'completed')
      .reduce((sum: number, b: DashboardBooking) => sum + (b.total_amount || 0), 0)
    return { totalBookings, upcomingCount, cancelledCount, totalSpent }
  }, [bookings, upcoming])

  const categoryForActiveTab = useMemo(() => (activeTab === 0 ? 'current' : activeTab === 1 ? 'upcoming' : 'completed') as 'current' | 'upcoming' | 'completed', [activeTab])

  const headerActions = (
    <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
      <Button variant="contained" onClick={() => navigate('/search')}>Find a trip</Button>
      <Button variant="outlined" onClick={load}>Refresh</Button>
      <Button variant="outlined" onClick={() => api.downloadDashboardCSV(categoryForActiveTab)}>Export CSV</Button>
      <Button variant="outlined" onClick={() => api.downloadDashboardPDF(categoryForActiveTab)}>Export PDF</Button>
    </Stack>
  )

  return (
    <Box>
      <PageHeader title="My Dashboard" subtitle="Track your trips, spending and suggestions" actions={headerActions} />

      {/* Metrics row */}
      <Grid container spacing={2} sx={{ mb: 3 }}>
        <Grid item xs={12} md={3}>
          <Card sx={{ p: 2, borderRadius: 3, transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }}>
            <Stack direction="row" spacing={2} alignItems="center">
              <Avatar sx={{ bgcolor: 'primary.main', backgroundImage: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(135deg, #1e88e5, #673ab7)' : 'linear-gradient(135deg, #60a5fa, #8b5cf6)' }}>
                <TrendingUpIcon />
              </Avatar>
              <Box>
                <Typography variant="overline" color="text.secondary">Upcoming trips</Typography>
                <Typography variant="h4" sx={{
                  background: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(90deg,#1e88e5,#673ab7)' : 'linear-gradient(90deg,#60a5fa,#8b5cf6)',
                  WebkitBackgroundClip: 'text',
                  color: 'transparent'
                }}>{metrics.upcomingCount}</Typography>
              </Box>
            </Stack>
          </Card>
        </Grid>
        <Grid item xs={12} md={3}>
          <Card sx={{ p: 2, borderRadius: 3, transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }}>
            <Stack direction="row" spacing={2} alignItems="center">
              <Avatar sx={{ bgcolor: 'success.main', backgroundImage: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(135deg, #22c55e, #06b6d4)' : 'linear-gradient(135deg, #34d399, #22d3ee)' }}>
                <AssignmentTurnedInIcon />
              </Avatar>
              <Box>
                <Typography variant="overline" color="text.secondary">Bookings</Typography>
                <Typography variant="h4">{metrics.totalBookings}</Typography>
              </Box>
            </Stack>
          </Card>
        </Grid>
        <Grid item xs={12} md={3}>
          <Card sx={{ p: 2, borderRadius: 3, transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }}>
            <Stack direction="row" spacing={2} alignItems="center">
              <Avatar sx={{ bgcolor: 'warning.main', backgroundImage: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(135deg, #f59e0b, #ef4444)' : 'linear-gradient(135deg, #fbbf24, #f87171)' }}>
                <PaymentsIcon />
              </Avatar>
              <Box>
                <Typography variant="overline" color="text.secondary">Total spent</Typography>
                <Typography variant="h4" sx={{
                  background: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(90deg,#f59e0b,#ef4444)' : 'linear-gradient(90deg,#fbbf24,#f87171)',
                  WebkitBackgroundClip: 'text',
                  color: 'transparent'
                }}>₹{metrics.totalSpent.toLocaleString()}</Typography>
              </Box>
            </Stack>
          </Card>
        </Grid>
        <Grid item xs={12} md={3}>
          <Card sx={{ p: 2, borderRadius: 3, transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }}>
            <Stack direction="row" spacing={2} alignItems="center">
              <Avatar sx={{ bgcolor: 'error.main', backgroundImage: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(135deg, #ef4444, #8b5cf6)' : 'linear-gradient(135deg, #f87171, #a78bfa)' }}>
                <CancelPresentationIcon />
              </Avatar>
              <Box>
                <Typography variant="overline" color="text.secondary">Cancelled</Typography>
                <Typography variant="h4">{metrics.cancelledCount}</Typography>
              </Box>
            </Stack>
          </Card>
        </Grid>
      </Grid>

      {/* Discovery CTA */}
      <Card sx={{ mb: 3, borderRadius: 3, p: 2, background: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(90deg, rgba(30,136,229,0.08), rgba(103,58,183,0.08))' : 'linear-gradient(90deg, rgba(144,202,249,0.12), rgba(99,102,241,0.12))' }}>
        <CardContent sx={{ py: 2 }}>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ xs: 'flex-start', md: 'center' }}>
            <Typography sx={{ flex: 1 }}>Plan your next journey with personalized picks tailored to your routes.</Typography>
            <Button variant="contained" endIcon={<ArrowForwardIcon />} onClick={() => navigate('/search')}>Search services</Button>
          </Stack>
        </CardContent>
      </Card>

      {/* AI Recommendations */}
      <Typography variant="h6" sx={{ mb: 1 }}>Recommended for you</Typography>
      <Grid container spacing={2} sx={{ mb: 4 }}>
        {(!recs || (recs.items || []).length === 0) && (
          <Grid item xs={12}>
            <Card variant="outlined" sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography color="text.secondary">No personalized recommendations yet. Book trips to help us learn your preferences.</Typography>
              </CardContent>
            </Card>
          </Grid>
        )}
        {(recs?.items || []).map((r: RecItem) => (
          <Grid item xs={12} md={6} key={r.trip_id}>
            <Card sx={{ borderRadius: 3, position: 'relative', overflow: 'hidden', transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }}>
              <Box sx={{ position: 'absolute', inset: 0, background: (t: Theme)=> t.palette.mode==='light' ? 'radial-gradient(800px 200px at 120% -60%, rgba(30,136,229,0.12), transparent 60%)' : 'radial-gradient(800px 200px at 120% -60%, rgba(99,102,241,0.18), transparent 60%)' }} />
              <CardContent sx={{ position: 'relative' }}>
                <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} alignItems={{ xs: 'flex-start', md: 'center' }}>
                  <Stack direction="row" spacing={1} alignItems="center">
                    <Chip size="small" label={r.mode} />
                    <Typography fontWeight={700}>{r.origin} → {r.destination}</Typography>
                  </Stack>
                  <Typography color="text.secondary">{formatDate(r.depart_at)}</Typography>
                  <Chip size="small" sx={{ ml: { md: 'auto' } }} label={`Score ${r.score.toFixed(2)}`} />
                </Stack>
              </CardContent>
              <CardActions sx={{ pt: 0, pb: 2, px: 2 }}>
                <Button size="small" onClick={()=> navigate(`/trip?id=${encodeURIComponent(r.trip_id)}`)}>View details</Button>
              </CardActions>
            </Card>
          </Grid>
        ))}
      </Grid>

      {/* Trips tabs */}
      {!!error && (
        <Typography color="error" sx={{ mb: 2 }}>{error}</Typography>
      )}
      <Tabs value={activeTab} onChange={(_e: React.SyntheticEvent, v: number)=> setActiveTab(v)} sx={{ mb: 2 }} variant="scrollable" allowScrollButtonsMobile>
        <Tab label={`Current (${current.length})`} />
        <Tab label={`Upcoming (${upcoming.length})`} />
        <Tab label={`Completed (${completed.length})`} />
      </Tabs>
      <Grid container spacing={2} sx={{ mb: 2 }}>
        {(activeTab === 0 ? current : activeTab === 1 ? upcoming : completed).length === 0 ? (
          <Grid item xs={12}>
            <Card variant="outlined" sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography color="text.secondary">{activeTab === 0 ? 'No current trips at the moment.' : activeTab === 1 ? 'No upcoming trips yet.' : 'No completed trips yet.'}</Typography>
              </CardContent>
            </Card>
          </Grid>
        ) : (
          (activeTab === 0 ? current : activeTab === 1 ? upcoming : completed).map((b: DashboardBooking) => (
            <Grid item xs={12} key={b.booking_id}>
              <Card sx={{ borderRadius: 3, cursor: 'pointer', transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }} onClick={() => setSelected(b)}>
                <CardContent>
                  <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ xs: 'flex-start', md: 'center' }}>
                    <Stack direction="row" spacing={1} alignItems="center">
                      <Typography variant="h6">{b.origin} → {b.destination}</Typography>
                      <Chip size="small" label={b.mode} variant="outlined" />
                    </Stack>
                    <Typography color="text.secondary">{formatDate(b.depart_at)} - {formatDate(b.arrive_at)}</Typography>
                    <Stack direction="row" spacing={1} alignItems="center" sx={{ ml: { md: 'auto' } }}>
                      <Chip size="small" label={b.state} color={b.state === 'confirmed' ? 'success' : b.state === 'pending_payment' ? 'warning' : b.state === 'cancelled' ? 'error' : 'default'} />
                      <Typography fontWeight={700}>₹{b.total_amount}</Typography>
                    </Stack>
                  </Stack>
                </CardContent>
              </Card>
            </Grid>
          ))
        )}
      </Grid>

      {/* Details dialog */}
      <Dialog fullWidth maxWidth="md" open={!!selected} onClose={() => setSelected(null)}>
        {selected && (
          <>
            <DialogTitle>
              <Stack direction="row" spacing={1} alignItems="center">
                <Typography variant="h6">{selected.origin} → {selected.destination}</Typography>
                <Chip size="small" label={selected.mode} />
                <Tooltip title="Booking reference">
                  <Chip size="small" variant="outlined" label={selected.ref} />
                </Tooltip>
                <Box sx={{ ml: 'auto' }}>
                  <Chip size="small" color={selected.state === 'confirmed' ? 'success' : selected.state === 'pending_payment' ? 'warning' : selected.state === 'cancelled' ? 'error' : 'default'} label={selected.state} />
                </Box>
              </Stack>
            </DialogTitle>
            <DialogContent dividers>
              <Grid container spacing={2}>
                <Grid item xs={12} md={6}>
                  <Card variant="outlined" sx={{ borderRadius: 3 }}>
                    <CardContent>
                      <Typography variant="subtitle2" color="text.secondary">Trip</Typography>
                      <Typography fontWeight={600} sx={{ mt: 0.5 }}>{formatDate(selected.depart_at)} → {formatDate(selected.arrive_at)}</Typography>
                      <Typography color="text.secondary">Mode: {selected.mode}</Typography>
                    </CardContent>
                  </Card>
                </Grid>
                <Grid item xs={12} md={6}>
                  <Card variant="outlined" sx={{ borderRadius: 3 }}>
                    <CardContent>
                      <Typography variant="subtitle2" color="text.secondary">Payment</Typography>
                      <Typography sx={{ mt: 0.5 }}>Amount: ₹{selected.total_amount}</Typography>
                      <Typography color="text.secondary">Status: {selected.payment_state || 'n/a'}</Typography>
                      {selected.state === 'cancelled' ? (
                        <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                          {typeof selected.penalty_amount === 'number' ? (
                            <Chip size="small" color="error" label={`Penalty ₹${selected.penalty_amount}`} />
                          ) : null}
                          {typeof selected.refund_amount === 'number' ? (
                            <Chip size="small" color="success" label={`Refund ₹${selected.refund_amount}`} />
                          ) : null}
                        </Stack>
                      ) : null}
                    </CardContent>
                  </Card>
                </Grid>
                <Grid item xs={12}>
                  <Card variant="outlined" sx={{ borderRadius: 3 }}>
                    <CardContent>
                      <Typography variant="subtitle2" color="text.secondary" gutterBottom>Passengers</Typography>
                      <Grid container spacing={1}>
                        {selected.items.map((i: DashboardPassengerItem, idx: number) => (
                          <Grid item key={idx}>
                            <Card variant="outlined" sx={{ borderRadius: 2 }}>
                              <CardContent>
                                <Stack spacing={0.5}>
                                  <Typography fontWeight={700}>{i.seat_no}</Typography>
                                  <Typography variant="body2">{i.name} {i.age ? `(${i.age})` : ''}</Typography>
                                  <Typography variant="body2" color="text.secondary">{i.gender} {i.nationality} {i.id_doc}</Typography>
                                  <Typography variant="body2" fontWeight={600}>₹{i.fare_amount}</Typography>
                                </Stack>
                              </CardContent>
                            </Card>
                          </Grid>
                        ))}
                      </Grid>
                    </CardContent>
                  </Card>
                </Grid>
                <Grid item xs={12}>
                  <Divider />
                  <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ xs: 'stretch', sm: 'center' }} sx={{ mt: 2 }}>
                    <Typography color="text.secondary">Created at: {formatDate(selected.created_at)}</Typography>
                    {selected.penalty_amount ? (
                      <Chip size="small" color="error" label={`Penalty: ₹${selected.penalty_amount}`} />
                    ) : null}
                    <Box sx={{ ml: { sm: 'auto' } }}>
                      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
                        <Button variant="outlined" onClick={() => setEditOpen(true)}>Edit passengers</Button>
                        {selected.state === 'confirmed' && new Date(selected.depart_at) > now ? (
                          <Button
                            variant="outlined"
                            startIcon={<SwapHorizIcon />}
                            disabled={changing}
                            onClick={() => {
                              setChangeOpen(true)
                              setChangeError('')
                              setChangeSearchSource(selected.origin)
                              setChangeSearchDest(selected.destination)
                              // Set default date to old trip's departure date
                              const depDate = new Date(selected.depart_at)
                              setChangeSearchDate(depDate.toISOString().split('T')[0])
                              setChangeSelectedTrip(null)
                              setChangeSelectedSeats([])
                              setChangeSearchResults([])
                            }}
                          >
                            Change booking
                          </Button>
                        ) : null}
                        {selected.state !== 'cancelled' && new Date(selected.depart_at) > now ? (
                          <Button
                            color="error"
                            variant="outlined"
                            disabled={canceling}
                            onClick={async () => {
                              if (!selected) return
                              const ok = window.confirm('Cancel this booking? Refunds follow policy (10% penalty if within 24h).')
                              if (!ok) return
                              setCanceling(true)
                              try {
                                const res = await api.cancelBooking(selected.booking_id)
                                // Merge result fields into selected
                                const updated = { ...selected, state: res.state, penalty_amount: res.penalty_amount ?? 0, payment_state: res.payment_state ?? selected.payment_state }
                                setSelected(updated)
                                setBookings((prev: DashboardBooking[]) => prev.map((b: DashboardBooking) => b.booking_id === updated.booking_id ? updated : b))
                                await load()
                              } catch (e: any) {
                                alert(e?.message || 'Failed to cancel booking')
                              } finally {
                                setCanceling(false)
                              }
                            }}
                          >
                            {canceling ? 'Cancelling...' : 'Cancel booking'}
                          </Button>
                        ) : null}
                        <Button variant="contained" onClick={() => setSelected(null)}>Close</Button>
                      </Stack>
                    </Box>
                  </Stack>
                </Grid>
              </Grid>
            </DialogContent>
          </>
        )}
      </Dialog>

      {/* Edit passengers dialog */}
      <Dialog fullWidth maxWidth="md" open={editOpen} onClose={() => setEditOpen(false)}>
        <DialogTitle>Edit passengers</DialogTitle>
        <DialogContent dividers>
          {selected ? (
            <Stack spacing={2}>
              {editError ? <Typography color="error">{editError}</Typography> : null}
              {selected.items.map((i: DashboardPassengerItem) => {
                const a: EditAssignment = editAssignments[i.seat_no] || { mode: 'custom' }
                const modeVal = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
                return (
                  <Card key={i.seat_no} variant="outlined" sx={{ borderRadius: 2 }}>
                    <CardContent>
                      <Stack spacing={2}>
                        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                          <Typography fontWeight={700} sx={{ minWidth: 72 }}>Seat {i.seat_no}</Typography>
                          <FormControl sx={{ minWidth: 200 }}>
                            <InputLabel id={`mode-${i.seat_no}`}>Passenger mode</InputLabel>
                            <Select
                              labelId={`mode-${i.seat_no}`}
                              label="Passenger mode"
                              value={modeVal}
                              onChange={(e: SelectChangeEvent) => setEditAssignments((prev: Record<string, EditAssignment>) => ({
                                ...prev,
                                [i.seat_no]: e.target.value === 'profile'
                                  ? { passenger_profile_id: passengerProfiles[0]?.id || '', mode: 'profile' }
                                  : { mode: 'custom', name: a.name || '', age: a.age || '', gender: a.gender || '', nationality: a.nationality || '', id_doc: a.id_doc || '' },
                              }))}
                            >
                              <MenuItem value="profile">Saved passenger</MenuItem>
                              <MenuItem value="custom">Custom details</MenuItem>
                            </Select>
                          </FormControl>
                        </Stack>
                        {modeVal === 'profile' ? (
                          <FormControl fullWidth>
                            <InputLabel id={`prof-${i.seat_no}`}>Passenger</InputLabel>
                            <Select
                              labelId={`prof-${i.seat_no}`}
                              label="Passenger"
                              value={a.passenger_profile_id || ''}
                              onChange={(e: SelectChangeEvent<string>) => setEditAssignments((prev: Record<string, EditAssignment>) => ({
                                ...prev,
                                [i.seat_no]: { ...(prev[i.seat_no] || {}), passenger_profile_id: (e.target.value ? Number(e.target.value) : '') as number | string, mode: 'profile' },
                              }))}
                            >
                              <MenuItem value=""><em>Select passenger</em></MenuItem>
                              {passengerProfiles.map((p: PassengerProfile) => (
                                <MenuItem key={p.id} value={p.id}>{p.name}{p.age ? ` (${p.age})` : ''}{p.id_doc ? ` • ${p.id_doc}` : ''}</MenuItem>
                              ))}
                            </Select>
                          </FormControl>
                        ) : (
                          <Grid container spacing={2}>
                            <Grid item xs={12} sm={6} md={4}>
                              <TextField fullWidth label="Name" value={a.name || ''} onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setEditAssignments((prev: Record<string, EditAssignment>) => ({ ...prev, [i.seat_no]: { ...(prev[i.seat_no] || {}), name: e.target.value, mode: 'custom' } }))} />
                            </Grid>
                            <Grid item xs={12} sm={6} md={2}>
                              <TextField fullWidth label="Age" type="number" value={a.age || ''} onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setEditAssignments((prev: Record<string, EditAssignment>) => ({ ...prev, [i.seat_no]: { ...(prev[i.seat_no] || {}), age: e.target.value, mode: 'custom' } }))} />
                            </Grid>
                            <Grid item xs={12} sm={6} md={3}>
                              <TextField fullWidth label="Gender" value={a.gender || ''} onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setEditAssignments((prev: Record<string, EditAssignment>) => ({ ...prev, [i.seat_no]: { ...(prev[i.seat_no] || {}), gender: e.target.value, mode: 'custom' } }))} />
                            </Grid>
                            <Grid item xs={12} sm={6} md={3}>
                              <TextField fullWidth label="Nationality" value={a.nationality || ''} onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setEditAssignments((prev: Record<string, EditAssignment>) => ({ ...prev, [i.seat_no]: { ...(prev[i.seat_no] || {}), nationality: e.target.value, mode: 'custom' } }))} />
                            </Grid>
                            <Grid item xs={12} sm={6} md={4}>
                              <TextField fullWidth label="ID document" value={a.id_doc || ''} onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setEditAssignments((prev: Record<string, EditAssignment>) => ({ ...prev, [i.seat_no]: { ...(prev[i.seat_no] || {}), id_doc: e.target.value, mode: 'custom' } }))} />
                            </Grid>
                          </Grid>
                        )}
                      </Stack>
                    </CardContent>
                  </Card>
                )
              })}
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mt: 1 }}>
                <Button
                  variant="contained"
                  disabled={saving || selected.items.some((it: DashboardPassengerItem) => {
                    const a: EditAssignment = editAssignments[it.seat_no] || { mode: 'custom' }
                    const mode = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
                    if (mode === 'profile') return !a.passenger_profile_id
                    return !(a.name && String(a.name).trim().length > 0)
                  })}
                  onClick={async () => {
                    if (!selected) return
                    setSaving(true)
                    setEditError('')
                    try {
                      const items = selected.items.map((it: DashboardPassengerItem) => {
                        const a: EditAssignment = editAssignments[it.seat_no] || { mode: 'custom' }
                        const mode = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
                        if (mode === 'profile') return { seat_no: it.seat_no, passenger_profile_id: a.passenger_profile_id }
                        return {
                          seat_no: it.seat_no,
                          passenger_name: a.name,
                          passenger_age: a.age || undefined,
                          passenger_gender: a.gender || undefined,
                          passenger_nationality: a.nationality || undefined,
                          passenger_id_doc: a.id_doc || undefined,
                        }
                      })
                      const updated = await api.updateBookingPassengers(selected.booking_id, items)
                      // Update local state
                      setSelected(updated as DashboardBooking)
                      setBookings((prev: DashboardBooking[]) => prev.map((b: DashboardBooking) => b.booking_id === (updated as any).booking_id ? (updated as DashboardBooking) : b))
                      setEditOpen(false)
                    } catch (e: any) {
                      setEditError(e?.message || 'Failed to save changes')
                    } finally {
                      setSaving(false)
                    }
                  }}
                >
                  {saving ? 'Saving...' : 'Save changes'}
                </Button>
                <Button variant="outlined" onClick={() => setEditOpen(false)} disabled={saving}>Cancel</Button>
              </Stack>
            </Stack>
          ) : null}
        </DialogContent>
      </Dialog>

      {/* AI Support */}
      <Card variant="outlined" sx={{ borderRadius: 3, mt: 3 }}>
        <CardContent>
          <Typography variant="h6" sx={{ mb: 1 }}>Ask AI Support</Typography>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
            <TextField fullWidth placeholder="Type your question (e.g., refund policy for my last booking)" value={supportMsg} onChange={(e: any) => setSupportMsg(e.target.value)} />
            <Button variant="contained" onClick={async ()=> {
              try { const res = await api.aiSupport(supportMsg || ''); setSupportReply(res.response || ''); } catch { setSupportReply('Sorry, support is unavailable right now.'); }
            }}>Ask</Button>
          </Stack>
          {supportReply ? (
            <Typography sx={{ mt: 2 }}>{supportReply}</Typography>
          ) : null}
        </CardContent>
      </Card>

      {/* Change Booking Dialog */}
      <Dialog fullWidth maxWidth="lg" open={changeOpen} onClose={() => !changing && setChangeOpen(false)}>
        <DialogTitle>
          <Stack direction="row" spacing={1} alignItems="center">
            <SwapHorizIcon />
            <Typography variant="h6">Change Booking</Typography>
            {selected && (
              <Chip size="small" label={`From: ${selected.origin} → ${selected.destination}`} />
            )}
          </Stack>
        </DialogTitle>
        <DialogContent dividers>
          {changeError && <Alert severity="error" sx={{ mb: 2 }}>{changeError}</Alert>}
          
          {!changeSelectedTrip ? (
            // Step 1: Search for new trip
            <Stack spacing={2}>
              <Typography variant="subtitle1">Search for a new trip</Typography>
              <Grid container spacing={2}>
                <Grid item xs={12} sm={4}>
                  <TextField
                    fullWidth
                    label="Source"
                    value={changeSearchSource}
                    onChange={(e) => setChangeSearchSource(e.target.value)}
                  />
                </Grid>
                <Grid item xs={12} sm={4}>
                  <TextField
                    fullWidth
                    label="Destination"
                    value={changeSearchDest}
                    onChange={(e) => setChangeSearchDest(e.target.value)}
                  />
                </Grid>
                <Grid item xs={12} sm={4}>
                  <TextField
                    fullWidth
                    type="date"
                    label="Travel Date"
                    value={changeSearchDate}
                    onChange={(e) => setChangeSearchDate(e.target.value)}
                    InputLabelProps={{ shrink: true }}
                  />
                </Grid>
              </Grid>
              <Button
                variant="contained"
                onClick={async () => {
                  if (!changeSearchSource || !changeSearchDest || !changeSearchDate) {
                    setChangeError('Please fill all search fields')
                    return
                  }
                  setChangeError('')
                  try {
                    const results = await api.searchServices(changeSearchSource, changeSearchDest, changeSearchDate)
                    setChangeSearchResults(results || [])
                    if ((results || []).length === 0) {
                      setChangeError('No trips found. Try different search criteria.')
                    }
                  } catch (e: any) {
                    setChangeError(e?.message || 'Failed to search trips')
                    setChangeSearchResults([])
                  }
                }}
              >
                Search Trips
              </Button>
              
              {changeSearchResults.length > 0 && (
                <Stack spacing={1}>
                  <Typography variant="subtitle2">Select a trip:</Typography>
                  {changeSearchResults.map((trip: any) => (
                    <Card
                      key={trip.id}
                      sx={{ cursor: 'pointer', '&:hover': { bgcolor: 'action.hover' } }}
                      onClick={() => {
                        setChangeSelectedTrip(trip)
                        const totalNodes = (trip?.stops?.length || 0) + 2
                        setChangeFromIndex(0)
                        setChangeToIndex(Math.max(1, totalNodes - 1))
                        setChangeSelectedSeats([])
                        // Load segment availability
                        api.segmentAvailability(trip.id, 0, Math.max(1, totalNodes - 1))
                          .then((r: any) => {
                            setChangeSegmentUnavailable(r.unavailable_seats || [])
                            setChangeSegmentPrice(r.segment_price || null)
                          })
                          .catch(() => {
                            setChangeSegmentUnavailable([])
                            setChangeSegmentPrice(null)
                          })
                      }}
                    >
                      <CardContent>
                        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems="center">
                          <Chip size="small" label={trip.mode} />
                          <Typography fontWeight={600}>{trip.origin} → {trip.destination}</Typography>
                          <Typography color="text.secondary" variant="body2">
                            {new Date(trip.depart_at).toLocaleString()}
                          </Typography>
                          <Box sx={{ ml: { sm: 'auto' } }}>
                            <Typography fontWeight={700}>₹{trip.dynamic_price || trip.base_price}</Typography>
                          </Box>
                        </Stack>
                      </CardContent>
                    </Card>
                  ))}
                </Stack>
              )}
            </Stack>
          ) : (
            // Step 2: Select seats and confirm
            <Stack spacing={2}>
              <Stack direction="row" spacing={1} alignItems="center" justifyContent="space-between">
                <Typography variant="subtitle1">
                  {changeSelectedTrip.mode?.toUpperCase()} {changeSelectedTrip.origin} → {changeSelectedTrip.destination}
                </Typography>
                <Button size="small" onClick={() => {
                  setChangeSelectedTrip(null)
                  setChangeSelectedSeats([])
                }}>
                  Change Trip
                </Button>
              </Stack>
              
              {changeSelectedTrip.stops?.length > 0 && (
                <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
                  <FormControl sx={{ minWidth: 200 }}>
                    <InputLabel>From</InputLabel>
                    <Select
                      value={changeFromIndex}
                      label="From"
                      onChange={(e) => {
                        const idx = Number(e.target.value)
                        setChangeFromIndex(idx)
                        if (changeToIndex <= idx) {
                          setChangeToIndex(idx + 1)
                        }
                        api.segmentAvailability(changeSelectedTrip.id, idx, changeToIndex)
                          .then((r: any) => {
                            setChangeSegmentUnavailable(r.unavailable_seats || [])
                            setChangeSegmentPrice(r.segment_price || null)
                          })
                          .catch(() => {})
                      }}
                    >
                      <MenuItem value={0}>{changeSelectedTrip.origin}</MenuItem>
                      {changeSelectedTrip.stops.map((s: any) => (
                        <MenuItem key={s.sequence} value={s.sequence}>{s.location}</MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                  <FormControl sx={{ minWidth: 200 }}>
                    <InputLabel>To</InputLabel>
                    <Select
                      value={changeToIndex}
                      label="To"
                      onChange={(e) => {
                        const idx = Number(e.target.value)
                        setChangeToIndex(idx)
                        api.segmentAvailability(changeSelectedTrip.id, changeFromIndex, idx)
                          .then((r: any) => {
                            setChangeSegmentUnavailable(r.unavailable_seats || [])
                            setChangeSegmentPrice(r.segment_price || null)
                          })
                          .catch(() => {})
                      }}
                    >
                      {changeSelectedTrip.stops.map((s: any) => (
                        <MenuItem key={s.sequence} value={s.sequence}>{s.location}</MenuItem>
                      ))}
                      <MenuItem value={(changeSelectedTrip.stops?.length || 0) + 1}>{changeSelectedTrip.destination}</MenuItem>
                    </Select>
                  </FormControl>
                </Stack>
              )}
              
              <Card variant="outlined">
                <CardContent>
                  <Typography variant="h6" gutterBottom>Select Seats</Typography>
                  <Typography color="text.secondary" sx={{ mb: 2 }}>
                    Fare: ₹{changeSegmentPrice ?? (changeSelectedTrip.dynamic_price ?? changeSelectedTrip.base_price)} per seat
                  </Typography>
                  <SeatGrid
                    rows={changeSelectedTrip.seat_rows || 10}
                    cols={changeSelectedTrip.seat_cols || 4}
                    ownedSeats={changeSegmentUnavailable}
                    selected={changeSelectedSeats}
                    onToggle={(seat) => {
                      setChangeSelectedSeats(prev =>
                        prev.includes(seat) ? prev.filter(s => s !== seat) : [...prev, seat]
                      )
                    }}
                  />
                </CardContent>
              </Card>
              
              {changeSelectedSeats.length > 0 && (
                <Card variant="outlined">
                  <CardContent>
                    <Typography variant="subtitle2" gutterBottom>Selected: {changeSelectedSeats.join(', ')}</Typography>
                    <Typography color="text.secondary">
                      Total: ₹{(changeSegmentPrice ?? (changeSelectedTrip.dynamic_price ?? changeSelectedTrip.base_price)) * changeSelectedSeats.length}
                    </Typography>
                    <Button
                      variant="contained"
                      sx={{ mt: 2 }}
                      onClick={() => {
                        // Initialize assignments
                        const next: Record<string, any> = {}
                        changeSelectedSeats.forEach(seat_no => {
                          if (!next[seat_no]) {
                            next[seat_no] = passengerProfiles[0]?.id
                              ? { mode: 'profile', passenger_profile_id: passengerProfiles[0].id }
                              : { mode: 'custom', name: '', age: '', gender: '', nationality: '', id_doc: '' }
                          }
                        })
                        setChangeAssignments(next)
                        setChangeAssignOpen(true)
                      }}
                    >
                      Assign Passengers
                    </Button>
                  </CardContent>
                </Card>
              )}
            </Stack>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            if (!changing) {
              setChangeOpen(false)
              setChangeSelectedTrip(null)
              setChangeSelectedSeats([])
              setChangeError('')
            }
          }} disabled={changing}>
            Cancel
          </Button>
          {changeSelectedTrip && changeSelectedSeats.length > 0 && (
            <Button
              variant="contained"
              disabled={changing || Object.keys(changeAssignments).length === 0 || changeSelectedSeats.some(seat_no => {
                const a: any = changeAssignments[seat_no] || {}
                const mode = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
                if (mode === 'profile') return !a.passenger_profile_id
                return !(a.name && String(a.name).trim().length > 0)
              })}
              onClick={async () => {
                if (!selected || !changeSelectedTrip) return
                setChanging(true)
                setChangeError('')
                try {
                  const seatsPayload = changeSelectedSeats.map(seat_no => {
                    const a = changeAssignments[seat_no] || {}
                    const mode = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
                    if (mode === 'profile') {
                      return { seat_no, passenger_profile_id: a.passenger_profile_id }
                    }
                    return {
                      seat_no,
                      passenger_name: a.name,
                      passenger_age: a.age || undefined,
                      passenger_gender: a.gender || undefined,
                      passenger_nationality: a.nationality || undefined,
                      passenger_id_doc: a.id_doc || undefined,
                    }
                  })
                  
                  const result = await api.changeBooking(selected.booking_id, {
                    new_trip_id: changeSelectedTrip.id,
                    seats: seatsPayload,
                    from_index: changeFromIndex,
                    to_index: changeToIndex,
                  })
                  
                  // Show summary
                  const summary = [
                    `Old Booking: ${result.old_booking_ref} (₹${result.old_booking_amount})`,
                    `New Booking: ${result.new_booking_ref} (₹${result.new_booking_amount})`,
                    result.penalty_amount > 0 ? `Penalty: ₹${result.penalty_amount}` : null,
                    result.refund_amount > 0 ? `Refund: ₹${result.refund_amount}` : null,
                    result.amount_due > 0 ? `Amount Due: ₹${result.amount_due}` : result.amount_due < 0 ? `Refund: ₹${Math.abs(result.amount_due)}` : 'No additional payment required',
                  ].filter(Boolean).join('\n')
                  
                  alert(`Booking changed successfully!\n\n${summary}\n\n${result.amount_due > 0 ? 'Please complete payment for the new booking.' : result.amount_due < 0 ? 'Refund will be processed to your account.' : 'Your new booking is confirmed!'}`)
                  
                  setChangeOpen(false)
                  setChangeSelectedTrip(null)
                  setChangeSelectedSeats([])
                  setChangeAssignments({})
                  setChangeError('')
                  await load()
                  setSelected(null)
                } catch (e: any) {
                  setChangeError(e?.message || 'Failed to change booking')
                } finally {
                  setChanging(false)
                }
              }}
            >
              {changing ? 'Processing...' : 'Confirm Change'}
            </Button>
          )}
        </DialogActions>
      </Dialog>

      {/* Change Booking - Passenger Assignment Dialog */}
      <Dialog fullWidth maxWidth="md" open={changeAssignOpen} onClose={() => setChangeAssignOpen(false)}>
        <DialogTitle>Assign Passengers to Seats</DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2}>
            {changeSelectedSeats.map((seat_no) => {
              const a = changeAssignments[seat_no] || {}
              const modeVal = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
              return (
                <Card key={seat_no} variant="outlined" sx={{ borderRadius: 2 }}>
                  <CardContent>
                    <Stack spacing={2}>
                      <Typography fontWeight={700}>Seat {seat_no}</Typography>
                      <FormControl fullWidth>
                        <InputLabel id={`change-mode-${seat_no}`}>Source</InputLabel>
                        <Select
                          labelId={`change-mode-${seat_no}`}
                          label="Source"
                          value={modeVal}
                          onChange={(e) => {
                            const mode = e.target.value
                            setChangeAssignments(prev => ({
                              ...prev,
                              [seat_no]: mode === 'profile'
                                ? { passenger_profile_id: passengerProfiles[0]?.id || '', mode }
                                : { mode, name: '', age: '', gender: '', nationality: '', id_doc: '' },
                            }))
                          }}
                        >
                          <MenuItem value="profile">Saved passenger</MenuItem>
                          <MenuItem value="custom">New passenger</MenuItem>
                        </Select>
                      </FormControl>
                      {modeVal === 'profile' ? (
                        <FormControl fullWidth>
                          <InputLabel id={`change-prof-${seat_no}`}>Passenger</InputLabel>
                          <Select
                            labelId={`change-prof-${seat_no}`}
                            label="Passenger"
                            value={a.passenger_profile_id || ''}
                            onChange={(e) => setChangeAssignments(prev => ({
                              ...prev,
                              [seat_no]: { ...(prev[seat_no] || {}), passenger_profile_id: e.target.value, mode: 'profile' },
                            }))}
                          >
                            <MenuItem value=""><em>Select passenger</em></MenuItem>
                            {passengerProfiles.map((p: PassengerProfile) => (
                              <MenuItem key={p.id} value={p.id}>{p.name}{p.age ? ` (${p.age})` : ''}{p.id_doc ? ` • ${p.id_doc}` : ''}</MenuItem>
                            ))}
                          </Select>
                        </FormControl>
                      ) : (
                        <Grid container spacing={2}>
                          <Grid item xs={12} sm={6}>
                            <TextField fullWidth label="Full name" value={a.name || ''} onChange={(e) => setChangeAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), name: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={3}>
                            <TextField fullWidth type="number" label="Age" value={a.age || ''} onChange={(e) => setChangeAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), age: Number(e.target.value) || '', mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={3}>
                            <TextField fullWidth label="Gender" value={a.gender || ''} onChange={(e) => setChangeAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), gender: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={6}>
                            <TextField fullWidth label="Nationality" value={a.nationality || ''} onChange={(e) => setChangeAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), nationality: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={6}>
                            <TextField fullWidth label="ID Document" value={a.id_doc || ''} onChange={(e) => setChangeAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), id_doc: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                        </Grid>
                      )}
                    </Stack>
                  </CardContent>
                </Card>
              )
            })}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setChangeAssignOpen(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={() => setChangeAssignOpen(false)}
            disabled={changeSelectedSeats.some(seat_no => {
              const a: any = changeAssignments[seat_no] || {}
              const mode = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
              if (mode === 'profile') return !a.passenger_profile_id
              return !(a.name && String(a.name).trim().length > 0)
            })}
          >
            Done
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

function formatDate(value?: string | null) {
  if (!value) return '-'
  try {
    const d = new Date(value)
    return `${d.toLocaleDateString()} ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
  } catch {
    return value
  }
}

