import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Box, Card, CardContent, Grid, Stack, Typography, Button, Dialog, DialogTitle, DialogContent, DialogActions, TextField, Alert, FormControl, InputLabel, Select, MenuItem, Chip, Divider } from '@mui/material'
import BusinessIcon from '@mui/icons-material/Business'
import PhoneIcon from '@mui/icons-material/Phone'
import EmailIcon from '@mui/icons-material/Email'
import LanguageIcon from '@mui/icons-material/Language'
import LocationOnIcon from '@mui/icons-material/LocationOn'
import SeatGrid from '../components/SeatGrid'
import { api } from '../lib/api'

export default function TripDetail() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const id = params.get('id')

  const [trip, setTrip] = useState<any | null>(null)
  const [lockedSeats, setLockedSeats] = useState<string[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string>('')

  const [selectedSeats, setSelectedSeats] = useState<string[]>([])
  const [passengers, setPassengers] = useState<any[]>([])
  const [fromIndex, setFromIndex] = useState<number>(0)
  const [toIndex, setToIndex] = useState<number>(0)
  const [segmentUnavailable, setSegmentUnavailable] = useState<string[]>([])
  const [segmentPrice, setSegmentPrice] = useState<number | null>(null)

  const [assignOpen, setAssignOpen] = useState<boolean>(false)
  const [assignments, setAssignments] = useState<Record<string, any>>({})

  const [paymentOpen, setPaymentOpen] = useState<boolean>(false)
  const [paymentId, setPaymentId] = useState<string>('')
  const [otp, setOtp] = useState<string>('')
  const [submitting, setSubmitting] = useState<boolean>(false)
  const esRef = useRef<EventSource | null>(null)

  useEffect(() => {
    const doLoad = async () => {
      setLoading(true)
      setError('')
      setTrip(null)
      try {
        if (!id) throw new Error('Missing trip id')
        const [svc, ppl] = await Promise.all([
          api.getService(id),
          api.listPassengers().catch(() => []),
        ])
        setTrip(svc)
        setPassengers(ppl || [])
        // Default segment: full trip
        const totalNodes = (svc?.stops?.length || 0) + 2
        setFromIndex(0)
        setToIndex(Math.max(1, totalNodes - 1))
        try {
          const r = await api.segmentAvailability(svc.id, 0, Math.max(1, totalNodes - 1))
          setSegmentUnavailable(r.unavailable_seats)
          setSegmentPrice(r.segment_price)
        } catch {}
      } catch (e: any) {
        setError(e?.message || 'Failed to load trip')
      } finally {
        setLoading(false)
      }
    }
    doLoad()
  }, [id])

  // Refresh segment availability whenever segment selection changes
  useEffect(() => {
    const run = async () => {
      if (!trip || !(toIndex > fromIndex)) return
      try {
        const r = await api.segmentAvailability(trip.id, fromIndex, toIndex)
        setSegmentUnavailable(r.unavailable_seats)
        setSegmentPrice(r.segment_price)
      } catch {
        setSegmentUnavailable([])
        setSegmentPrice(null)
      }
    }
    run()
  }, [trip, fromIndex, toIndex])

  // Subscribe to real-time availability and price updates via SSE
  useEffect(() => {
    if (!id) return
    try {
      // Close any previous stream
      if (esRef.current) {
        try { esRef.current.close() } catch {}
      }
      const es = api.streamAvailability(id)
      esRef.current = es
      es.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data)
          setTrip((prev: any) => prev ? ({
            ...prev,
            dynamic_price: data.dynamic_price ?? prev.dynamic_price ?? prev.base_price,
            occupied_seats: Array.isArray(data.occupied_seats) ? data.occupied_seats : (prev.occupied_seats || []),
          }) : prev)
          setLockedSeats(Array.isArray(data.locked_seats) ? data.locked_seats : [])
        } catch {
          // ignore malformed events
        }
      }
      es.onerror = () => {
        // Backoff: close and retry after a short delay
        try { es.close() } catch {}
        esRef.current = null
        setTimeout(() => {
          try { if (id && !esRef.current) esRef.current = api.streamAvailability(id) } catch {}
        }, 1500)
      }
    } catch {
      // ignore stream setup failures; user still sees static data
    }
    return () => {
      if (esRef.current) {
        try { esRef.current.close() } catch {}
        esRef.current = null
      }
    }
  }, [id])

  const selectedAssignments = useMemo(
    () => selectedSeats.map(seat_no => ({ seat_no, ...(assignments[seat_no] || {}) })),
    [selectedSeats, assignments]
  )

  if (loading) {
    return (
      <Box>
        {!!error && (<Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>)}
        {!error && (<Typography>Loading...</Typography>)}
      </Box>
    )
  }

  if (!trip) {
    return (
      <Box>
        <Alert severity="error" sx={{ mb: 2 }}>{error || 'Trip not found'}</Alert>
        <Stack direction="row" spacing={1}>
          <Button variant="outlined" onClick={() => navigate(-1)}>Back</Button>
        </Stack>
      </Box>
    )
  }

  return (
    <Box>
      {!!error && (<Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>)}
      <Typography variant="h5" gutterBottom>{trip.mode?.toUpperCase()} {trip.origin} → {trip.destination}</Typography>
      <Typography color="text.secondary" gutterBottom>{new Date(trip.depart_at).toLocaleString()} — {new Date(trip.arrive_at).toLocaleString()}</Typography>

      <Grid container spacing={2}>
        <Grid item xs={12} md={8}>
          <Card sx={{ borderRadius: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Seat Map</Typography>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ mb: 2 }}>
                <FormControl fullWidth sx={{ maxWidth: 240 }}>
                  <InputLabel id="from-idx">From</InputLabel>
                  <Select labelId="from-idx" label="From" value={fromIndex} onChange={(e) => setFromIndex(Number(e.target.value))}>
                    <MenuItem value={0}>{trip.origin}</MenuItem>
                    {trip.stops?.map((s: any) => (<MenuItem key={s.sequence} value={s.sequence}>{s.location}</MenuItem>))}
                  </Select>
                </FormControl>
                <FormControl fullWidth sx={{ maxWidth: 240 }}>
                  <InputLabel id="to-idx">To</InputLabel>
                  <Select labelId="to-idx" label="To" value={toIndex} onChange={(e) => setToIndex(Number(e.target.value))}>
                    {trip.stops?.map((s: any) => (<MenuItem key={s.sequence} value={s.sequence}>{s.location}</MenuItem>))}
                    <MenuItem value={(trip.stops?.length || 0) + 1}>{trip.destination}</MenuItem>
                  </Select>
                </FormControl>
                <Button variant="outlined" onClick={async () => {
                  try {
                    const r = await api.segmentAvailability(trip.id, fromIndex, toIndex)
                    setSegmentUnavailable(r.unavailable_seats)
                    setSegmentPrice(r.segment_price)
                  } catch (e: any) {
                    setSegmentUnavailable([])
                    setSegmentPrice(null)
                  }
                }}>Check segment</Button>
              </Stack>
              <SeatGrid
                rows={trip.seat_rows}
                cols={trip.seat_cols}
                ownedSeats={[...new Set(segmentUnavailable)]} 
                selected={selectedSeats}
                onToggle={(seat) => setSelectedSeats(prev => prev.includes(seat) ? prev.filter(s => s !== seat) : [...prev, seat])}
              />
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={4}>
          <Stack spacing={2}>
            <Card sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography variant="h6" gutterBottom>Summary</Typography>
                <Typography sx={{ mb: 1 }}>Selected: {selectedSeats.join(', ') || '-'}</Typography>
                <Typography color="text.secondary">
                  Fare: ₹{segmentPrice ?? (trip.dynamic_price ?? trip.base_price)} per seat {segmentPrice ? '(segment)' : (trip.dynamic_price && trip.dynamic_price !== trip.base_price ? `(base ₹${trip.base_price})` : '')}
                </Typography>
                <Stack direction="row" spacing={1} sx={{ mt: 2 }}>
                <Button
                  variant="contained"
                  disabled={selectedSeats.length === 0 || submitting}
                  onClick={() => {
                    // Initialize assignment map for selected seats
                    setAssignments(prev => {
                      const next = { ...prev }
                      selectedSeats.forEach(seat_no => {
                        if (!next[seat_no]) {
                          next[seat_no] = passengers[0]?.id
                            ? { mode: 'profile', passenger_profile_id: passengers[0].id }
                            : { mode: 'custom', name: '', age: '', gender: '', nationality: '', id_doc: '' }
                        }
                      })
                      // Drop any non-selected entries
                      Object.keys(next).forEach(k => { if (!selectedSeats.includes(k)) delete (next as any)[k] })
                      return next
                    })
                    setAssignOpen(true)
                  }}
                >Continue                </Button>
              </Stack>
            </CardContent>
          </Card>

          {/* Provider Information */}
          {trip.provider && (
            <Card sx={{ borderRadius: 3 }}>
              <CardContent>
                <Stack spacing={2}>
                  <Stack direction="row" spacing={1} alignItems="center">
                    <BusinessIcon color="primary" />
                    <Typography variant="h6">Service Provider</Typography>
                  </Stack>
                  <Divider />
                  <Box>
                    <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 1 }}>
                      {trip.provider.company_name || trip.provider.legal_name || 'Provider'}
                    </Typography>
                    {trip.provider.description && (
                      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                        {trip.provider.description}
                      </Typography>
                    )}
                  </Box>
                  <Stack spacing={1}>
                    {trip.provider.phone && (
                      <Stack direction="row" spacing={1} alignItems="center">
                        <PhoneIcon fontSize="small" color="action" />
                        <Typography variant="body2">{trip.provider.phone}</Typography>
                      </Stack>
                    )}
                    {trip.provider.contact_email && (
                      <Stack direction="row" spacing={1} alignItems="center">
                        <EmailIcon fontSize="small" color="action" />
                        <Typography variant="body2">{trip.provider.contact_email}</Typography>
                      </Stack>
                    )}
                    {trip.provider.website && (
                      <Stack direction="row" spacing={1} alignItems="center">
                        <LanguageIcon fontSize="small" color="action" />
                        <Typography variant="body2">
                          <a href={trip.provider.website} target="_blank" rel="noopener noreferrer" style={{ color: 'inherit', textDecoration: 'none' }}>
                            {trip.provider.website}
                          </a>
                        </Typography>
                      </Stack>
                    )}
                    {(trip.provider.address || trip.provider.city || trip.provider.state) && (
                      <Stack direction="row" spacing={1} alignItems="flex-start">
                        <LocationOnIcon fontSize="small" color="action" sx={{ mt: 0.5 }} />
                        <Typography variant="body2">
                          {[trip.provider.address, trip.provider.city, trip.provider.state, trip.provider.country, trip.provider.postal_code]
                            .filter(Boolean)
                            .join(', ')}
                        </Typography>
                      </Stack>
                    )}
                    {trip.provider.license_id && (
                      <Chip size="small" label={`License: ${trip.provider.license_id}`} variant="outlined" />
                    )}
                  </Stack>
                </Stack>
              </CardContent>
            </Card>
          )}
        </Stack>
        </Grid>
      </Grid>

      <Dialog fullWidth maxWidth="md" open={assignOpen} onClose={() => setAssignOpen(false)}>
        <DialogTitle>Assign passengers to seats</DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2}>
            {!!trip?.stops?.length && (
              <Card variant="outlined" sx={{ borderRadius: 2 }}>
                <CardContent>
                  <Typography variant="subtitle2" color="text.secondary" gutterBottom>Stops & timings</Typography>
                  <Stack spacing={0.5}>
                    <Typography variant="body2">0. {trip.origin} — depart {new Date(trip.depart_at).toLocaleString()}</Typography>
                    {trip.stops.map((s: any) => (
                      <Typography key={s.sequence} variant="body2">{s.sequence}. {s.location} {s.arrive_at ? `arrive ${new Date(s.arrive_at).toLocaleString()}` : ''} {s.depart_at ? `• depart ${new Date(s.depart_at).toLocaleString()}` : ''}</Typography>
                    ))}
                    <Typography variant="body2">{(trip.stops?.length || 0) + 1}. {trip.destination} — arrive {new Date(trip.arrive_at).toLocaleString()}</Typography>
                  </Stack>
                </CardContent>
              </Card>
            )}
            {selectedAssignments.map(({ seat_no }) => {
              const a = assignments[seat_no] || {}
              const modeVal = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
              return (
                <Card key={seat_no} variant="outlined" sx={{ borderRadius: 2 }}>
                  <CardContent>
                    <Stack spacing={2}>
                      <Typography fontWeight={700}>Seat {seat_no}</Typography>
                      <FormControl fullWidth>
                        <InputLabel id={`mode-${seat_no}`}>Source</InputLabel>
                        <Select
                          labelId={`mode-${seat_no}`}
                          label="Source"
                          value={modeVal}
                          onChange={(e) => {
                            const mode = e.target.value
                            setAssignments(prev => ({
                              ...prev,
                              [seat_no]: mode === 'profile'
                                ? { passenger_profile_id: passengers[0]?.id || '', mode }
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
                          <InputLabel id={`prof-${seat_no}`}>Passenger</InputLabel>
                          <Select
                            labelId={`prof-${seat_no}`}
                            label="Passenger"
                            value={a.passenger_profile_id || ''}
                            onChange={(e) => setAssignments(prev => ({
                              ...prev,
                              [seat_no]: { ...(prev[seat_no] || {}), passenger_profile_id: e.target.value, mode: 'profile' },
                            }))}
                          >
                            <MenuItem value=""><em>Select passenger</em></MenuItem>
                            {passengers.map((p: any) => (
                              <MenuItem key={p.id} value={p.id}>{p.name}{p.age ? ` (${p.age})` : ''}{p.id_doc ? ` • ${p.id_doc}` : ''}</MenuItem>
                            ))}
                          </Select>
                        </FormControl>
                      ) : (
                        <Grid container spacing={2}>
                          <Grid item xs={12} sm={6}>
                            <TextField fullWidth label="Full name" value={a.name || ''} onChange={(e) => setAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), name: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={3}>
                            <TextField fullWidth type="number" label="Age" value={a.age || ''} onChange={(e) => setAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), age: Number(e.target.value) || '', mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={3}>
                            <TextField fullWidth label="Gender" value={a.gender || ''} onChange={(e) => setAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), gender: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={6}>
                            <TextField fullWidth label="Nationality" value={a.nationality || ''} onChange={(e) => setAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), nationality: e.target.value, mode: 'custom' } }))} />
                          </Grid>
                          <Grid item xs={12} sm={6}>
                            <TextField fullWidth label="ID Document" value={a.id_doc || ''} onChange={(e) => setAssignments(prev => ({ ...prev, [seat_no]: { ...(prev[seat_no] || {}), id_doc: e.target.value, mode: 'custom' } }))} />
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
          <Button onClick={() => setAssignOpen(false)} disabled={submitting}>Cancel</Button>
          <Button
            variant="contained"
            disabled={submitting || selectedSeats.some(seat_no => {
              const a: any = assignments[seat_no] || {}
              const mode = a.mode || (a.passenger_profile_id ? 'profile' : 'custom')
              if (mode === 'profile') return !a.passenger_profile_id
              return !(a.name && String(a.name).trim().length > 0)
            })}
            onClick={async () => {
              setSubmitting(true)
              setError('')
              try {
                const seatsPayload = selectedSeats.map(seat_no => {
                  const a = assignments[seat_no] || {}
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
                // Require valid segment
                if (!(toIndex > fromIndex)) throw new Error('Invalid segment')
                const init = await api.initiateBooking({ trip_id: trip.id, seats: seatsPayload, from_index: fromIndex, to_index: toIndex })
                const pay = await api.paymentStart(init.booking_id)
                setAssignOpen(false)
                setPaymentId(pay.payment_id)
                setPaymentOpen(true)
              } catch (e: any) {
                setError(e?.message || 'Failed to start booking/payment')
              } finally {
                setSubmitting(false)
              }
            }}
          >Confirm & Pay</Button>
        </DialogActions>
      </Dialog>

      <Dialog open={paymentOpen} onClose={() => setPaymentOpen(false)}>
        <DialogTitle>Enter Payment OTP</DialogTitle>
        <DialogContent>
          <Typography sx={{ mb: 1 }} color="text.secondary">We sent an OTP to your email. Enter it below to confirm payment.</Typography>
          <TextField autoFocus fullWidth label="OTP" value={otp} onChange={(e) => setOtp(e.target.value)} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPaymentOpen(false)} disabled={submitting}>Cancel</Button>
          <Button
            variant="contained"
            disabled={!paymentId || otp.trim().length === 0 || submitting}
            onClick={async () => {
              setSubmitting(true)
              setError('')
              try {
                const res = await api.paymentVerify(paymentId, otp.trim())
                setPaymentOpen(false)
                setOtp('')
                setPaymentId('')
                // Reload trip to refresh occupied seats
                try { if (id) setTrip(await api.getService(id)) } catch {}
                setSelectedSeats([])
                if (res.state === 'confirmed') {
                  navigate('/dashboard')
                } else {
                  setError('Payment not confirmed')
                }
              } catch (e: any) {
                setError(e?.message || 'Payment verification failed')
              } finally {
                setSubmitting(false)
              }
            }}
          >Verify</Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

