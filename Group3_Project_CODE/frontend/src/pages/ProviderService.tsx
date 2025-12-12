import { useMemo, useState, ChangeEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import PageHeader from '../components/PageHeader'
import SeatGrid from '../components/SeatGrid'
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  Grid,
  IconButton,
  InputAdornment,
  MenuItem,
  Paper,
  Snackbar,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material'
import DirectionsBusIcon from '@mui/icons-material/DirectionsBus'
import TrainIcon from '@mui/icons-material/Train'
import FlightIcon from '@mui/icons-material/Flight'
import DirectionsBoatIcon from '@mui/icons-material/DirectionsBoat'
import DeleteIcon from '@mui/icons-material/Delete'

type OccupiedSeat = { row: number; col: number }
type StopItem = { sequence: number; location: string; arrive_at: string | null; depart_at: string | null }
type ServicePayload = {
  mode: 'bus' | 'train' | 'flight' | 'ferry'
  origin: string
  destination: string
  depart_at: string | ''
  arrive_at: string | ''
  base_price: number
  seat_rows: number
  seat_cols: number
  occupied_seats: OccupiedSeat[]
  stops: StopItem[]
}

function toLocalInput(datetimeIso: string | ''): string {
  if (!datetimeIso) return ''
  try {
    const d = new Date(datetimeIso)
    const pad = (n: number) => String(n).padStart(2, '0')
    const y = d.getFullYear()
    const m = pad(d.getMonth() + 1)
    const day = pad(d.getDate())
    const h = pad(d.getHours())
    const min = pad(d.getMinutes())
    return `${y}-${m}-${day}T${h}:${min}`
  } catch {
    return ''
  }
}

function fromLocalInput(localValue: string): string | '' {
  if (!localValue) return ''
  try { return new Date(localValue).toISOString() } catch { return '' }
}

function minutesBetween(a?: string | '', b?: string | ''): number | null {
  if (!a || !b) return null
  try { return Math.max(0, Math.floor((new Date(b).getTime() - new Date(a).getTime()) / 60000)) } catch { return null }
}

function formatDuration(mins: number | null): string {
  if (mins == null) return '—'
  const h = Math.floor(mins / 60)
  const m = mins % 60
  if (h <= 0) return `${m}m`
  if (m === 0) return `${h}h`
  return `${h}h ${m}m`
}

function seatLabel(row: number, col: number) {
  return `${row + 1}${String.fromCharCode(65 + col)}`
}
function labelToRowCol(label: string): { row: number; col: number } | null {
  if (!label) return null
  const match = label.match(/^(\d+)([A-Z])$/i)
  if (!match) return null
  const row = parseInt(match[1], 10) - 1
  const col = match[2].toUpperCase().charCodeAt(0) - 65
  if (isNaN(row) || isNaN(col)) return null
  return { row, col }
}

export default function ProviderService() {
  const navigate = useNavigate()
  const [payload, setPayload] = useState<ServicePayload>({
    mode: 'bus',
    origin: '',
    destination: '',
    depart_at: '',
    arrive_at: '',
    base_price: 499,
    seat_rows: 10,
    seat_cols: 4,
    occupied_seats: [],
    stops: [],
  })
  const [blockedSeatLabels, setBlockedSeatLabels] = useState<string[]>([])
  const [departLocal, setDepartLocal] = useState<string>('')
  const [arriveLocal, setArriveLocal] = useState<string>('')
  const [submitting, setSubmitting] = useState(false)
  const [snack, setSnack] = useState<{ open: boolean; message: string; severity: 'success'|'error'|'info' }>(()=> ({ open: false, message: '', severity: 'success' }))

  const durationMins = useMemo(()=> minutesBetween(payload.depart_at, payload.arrive_at), [payload.depart_at, payload.arrive_at])
  const seatsTotal = useMemo(()=> Math.max(0, payload.seat_rows * payload.seat_cols), [payload.seat_rows, payload.seat_cols])

  const errors = useMemo(()=>{
    const e: Record<string, string> = {}
    if (!payload.origin.trim()) e.origin = 'Origin is required'
    if (!payload.destination.trim()) e.destination = 'Destination is required'
    if (!payload.depart_at) e.depart_at = 'Departure time is required'
    if (!payload.arrive_at) e.arrive_at = 'Arrival time is required'
    if (payload.depart_at && payload.arrive_at && new Date(payload.arrive_at) <= new Date(payload.depart_at)) e.arrive_at = 'Arrival must be after departure'
    if (payload.base_price <= 0) e.base_price = 'Enter a positive price'
    if (payload.seat_rows <= 0 || payload.seat_cols <= 0) e.seat_matrix = 'Rows and columns must be positive'
    return e
  }, [payload])

  const canSubmit = Object.keys(errors).length === 0 && !submitting

  const modeIcon = (m: string) => {
    switch (m) {
      case 'bus': return <DirectionsBusIcon />
      case 'train': return <TrainIcon />
      case 'flight': return <FlightIcon />
      case 'ferry': return <DirectionsBoatIcon />
      default: return <DirectionsBusIcon />
    }
  }

  const reset = () => {
    setPayload({ mode: 'bus', origin: '', destination: '', depart_at: '', arrive_at: '', base_price: 499, seat_rows: 10, seat_cols: 4, occupied_seats: [], stops: [] })
    setBlockedSeatLabels([])
    setDepartLocal('')
    setArriveLocal('')
  }

  const onToggleSeat = (seat: string) => {
    setBlockedSeatLabels((prev: string[]) => prev.includes(seat) ? prev.filter((s: string) => s !== seat) : [...prev, seat])
  }

  const submit = async () => {
    setSubmitting(true)
    try {
      const occupied: OccupiedSeat[] = blockedSeatLabels
        .map(labelToRowCol)
        .filter((x: { row: number; col: number } | null): x is { row: number; col: number } => !!x)
        .filter(({ row, col }: { row: number; col: number }) => row >= 0 && row < payload.seat_rows && col >= 0 && col < payload.seat_cols)
      const toSend: ServicePayload = { ...payload, occupied_seats: occupied }
      const r = await api.createService(toSend)
      setSnack({ open: true, message: `Service created • #${String(r.id).slice(0,8)}`, severity: 'success' })
      setTimeout(()=> navigate('/provider/home'), 900)
    } catch (e: any) {
      setSnack({ open: true, message: e?.message || 'Failed to create service', severity: 'error' })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Box>
      <PageHeader
        title="Create Service"
        subtitle="Publish a new trip with clear timings, seats, and pricing"
      />

      <Grid container spacing={2.5}>
        <Grid item xs={12} md={8}>
          <Paper sx={{ p: 2.5, borderRadius: 3 }}>
            <Grid container spacing={2}>
              <Grid item xs={12}>
                <Typography variant="subtitle2" color="text.secondary">Basics</Typography>
              </Grid>
              <Grid item xs={12} sm={4}>
                <TextField
                  select
                  fullWidth
                  label="Mode"
                  value={payload.mode}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> setPayload({ ...payload, mode: e.target.value as ServicePayload['mode'] })}
                  helperText="Choose how you operate"
                >
                  <MenuItem value="bus"><Stack direction="row" spacing={1} alignItems="center">{modeIcon('bus')}<span>Bus</span></Stack></MenuItem>
                  <MenuItem value="train"><Stack direction="row" spacing={1} alignItems="center">{modeIcon('train')}<span>Train</span></Stack></MenuItem>
                  <MenuItem value="flight"><Stack direction="row" spacing={1} alignItems="center">{modeIcon('flight')}<span>Flight</span></Stack></MenuItem>
                  <MenuItem value="ferry"><Stack direction="row" spacing={1} alignItems="center">{modeIcon('ferry')}<span>Ferry</span></Stack></MenuItem>
                </TextField>
              </Grid>
              <Grid item xs={12} sm={4}>
                <TextField
                  fullWidth
                  label="Origin"
                  value={payload.origin}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> setPayload({ ...payload, origin: e.target.value })}
                  error={!!errors.origin}
                  helperText={errors.origin || 'City or station'}
                />
              </Grid>
              <Grid item xs={12} sm={4}>
                <TextField
                  fullWidth
                  label="Destination"
                  value={payload.destination}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> setPayload({ ...payload, destination: e.target.value })}
                  error={!!errors.destination}
                  helperText={errors.destination || 'City or station'}
                />
              </Grid>

              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  type="datetime-local"
                  label="Departure"
                  value={departLocal}
                  InputLabelProps={{ shrink: true }}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> {
                    const local = e.target.value
                    setDepartLocal(local)
                    setPayload({ ...payload, depart_at: fromLocalInput(local) || '' })
                  }}
                  error={!!errors.depart_at}
                  helperText={errors.depart_at || 'Local time'}
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  type="datetime-local"
                  label="Arrival"
                  value={arriveLocal}
                  InputLabelProps={{ shrink: true }}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> {
                    const local = e.target.value
                    setArriveLocal(local)
                    setPayload({ ...payload, arrive_at: fromLocalInput(local) || '' })
                  }}
                  error={!!errors.arrive_at}
                  helperText={errors.arrive_at || 'Local time'}
                />
              </Grid>

              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  type="number"
                  label="Base Price"
                  value={payload.base_price}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> setPayload({ ...payload, base_price: Number(e.target.value) })}
                  error={!!errors.base_price}
                  helperText={errors.base_price || 'Per seat'}
                  InputProps={{ startAdornment: <InputAdornment position="start">₹</InputAdornment> }}
                />
              </Grid>

              <Grid item xs={12}>
                <Divider sx={{ my: 0.5 }} />
              </Grid>

              <Grid item xs={12}>
                <Typography variant="subtitle2" color="text.secondary">Seat Configuration</Typography>
              </Grid>

              <Grid item xs={6} sm={3}>
                <TextField
                  fullWidth
                  type="number"
                  label="Rows"
                  value={payload.seat_rows}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> setPayload({ ...payload, seat_rows: Math.max(1, Number(e.target.value)) })}
                  error={!!errors.seat_matrix}
                />
              </Grid>
              <Grid item xs={6} sm={3}>
                <TextField
                  fullWidth
                  type="number"
                  label="Columns"
                  value={payload.seat_cols}
                  onChange={(e: ChangeEvent<HTMLInputElement>)=> setPayload({ ...payload, seat_cols: Math.max(1, Number(e.target.value)) })}
                  error={!!errors.seat_matrix}
                  helperText={errors.seat_matrix || ''}
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <Card variant="outlined" sx={{ borderRadius: 2 }}>
                  <CardContent>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>Block Seats (optional)</Typography>
                    <SeatGrid
                      rows={payload.seat_rows}
                      cols={payload.seat_cols}
                      ownedSeats={blockedSeatLabels}
                      selected={[]}
                      onToggle={onToggleSeat}
                    />
                    <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                      {blockedSeatLabels.map((s: string)=> (
                        <Chip key={s} label={s} onDelete={()=> onToggleSeat(s)} />
                      ))}
                      {blockedSeatLabels.length === 0 && (
                        <Typography variant="caption" color="text.secondary">Click seats to block them from booking</Typography>
                      )}
                    </Stack>
                  </CardContent>
                </Card>
              </Grid>

              <Grid item xs={12}>
                <Divider sx={{ my: 0.5 }} />
              </Grid>

              <Grid item xs={12}>
                <Typography variant="subtitle2" color="text.secondary">Stops (optional)</Typography>
              </Grid>
              <Grid item xs={12}>
                <Stack spacing={1}>
                  {(payload.stops || []).map((s: StopItem, idx: number) => (
                    <Card key={idx} variant="outlined" sx={{ borderRadius: 2 }}>
                      <CardContent>
                        <Grid container spacing={1} alignItems="center">
                          <Grid item xs={12} sm={2}>
                            <TextField size="small" type="number" label="Seq" fullWidth value={s.sequence ?? ''} onChange={(e: ChangeEvent<HTMLInputElement>)=> {
                              const v = Number(e.target.value)
                              const next = [...payload.stops]; next[idx] = { ...next[idx], sequence: v }; setPayload({ ...payload, stops: next })
                            }} />
                          </Grid>
                          <Grid item xs={12} sm={4}>
                            <TextField size="small" label="Location" fullWidth value={s.location ?? ''} onChange={(e: ChangeEvent<HTMLInputElement>)=> {
                              const next = [...payload.stops]; next[idx] = { ...next[idx], location: e.target.value }; setPayload({ ...payload, stops: next })
                            }} />
                          </Grid>
                          <Grid item xs={12} sm={3}>
                            <TextField size="small" type="datetime-local" label="Arrive" InputLabelProps={{ shrink: true }} fullWidth value={s.arrive_at ? toLocalInput(s.arrive_at) : ''} onChange={(e: ChangeEvent<HTMLInputElement>)=> {
                              const iso = e.target.value ? fromLocalInput(e.target.value) : ''
                              const next = [...payload.stops]; next[idx] = { ...next[idx], arrive_at: iso || null }; setPayload({ ...payload, stops: next })
                            }} />
                          </Grid>
                          <Grid item xs={12} sm={3}>
                            <TextField size="small" type="datetime-local" label="Depart" InputLabelProps={{ shrink: true }} fullWidth value={s.depart_at ? toLocalInput(s.depart_at) : ''} onChange={(e: ChangeEvent<HTMLInputElement>)=> {
                              const iso = e.target.value ? fromLocalInput(e.target.value) : ''
                              const next = [...payload.stops]; next[idx] = { ...next[idx], depart_at: iso || null }; setPayload({ ...payload, stops: next })
                            }} />
                          </Grid>
                          <Grid item xs={12}>
                            <Stack direction="row" spacing={1}>
                              <Tooltip title="Remove stop"><IconButton aria-label="delete" onClick={()=> { const next = [...payload.stops]; next.splice(idx, 1); setPayload({ ...payload, stops: next }) }}><DeleteIcon /></IconButton></Tooltip>
                            </Stack>
                          </Grid>
                        </Grid>
                      </CardContent>
                    </Card>
                  ))}
                  <Button size="small" variant="outlined" onClick={()=> setPayload({ ...payload, stops: [...(payload.stops || []), { sequence: (payload.stops?.length || 0) + 1, location: '', arrive_at: null, depart_at: null }] })}>Add stop</Button>
                </Stack>
              </Grid>

              <Grid item xs={12}>
                <Stack direction="row" spacing={1}>
                  <Button disabled={!canSubmit} variant="contained" onClick={submit}>Create Service</Button>
                  <Button variant="text" onClick={reset}>Reset</Button>
                </Stack>
              </Grid>
            </Grid>
          </Paper>
        </Grid>

        <Grid item xs={12} md={4}>
          <Stack spacing={2}>
            <Card sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography variant="subtitle2" color="text.secondary" gutterBottom>Live Summary</Typography>
                <Stack spacing={1}>
                  <Stack direction="row" spacing={1} alignItems="center">
                    {modeIcon(payload.mode)}
                    <Typography fontWeight={700}>{payload.mode.toUpperCase()}</Typography>
                  </Stack>
                  <Typography>{payload.origin || '—'} → {payload.destination || '—'}</Typography>
                  <Typography color="text.secondary">Duration: {formatDuration(durationMins)}</Typography>
                  <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
                    <Chip label={`Base ₹${payload.base_price || 0}`} size="small" />
                    <Chip label={`${seatsTotal} seats`} size="small" />
                    {blockedSeatLabels.length > 0 && <Chip label={`${blockedSeatLabels.length} blocked`} size="small" color="warning" />}
                  </Stack>
                </Stack>
              </CardContent>
            </Card>

            <Card sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography variant="subtitle2" color="text.secondary" gutterBottom>Tips</Typography>
                <Stack spacing={0.5}>
                  <Typography variant="body2" color="text.secondary">• Aim for realistic arrival times.</Typography>
                  <Typography variant="body2" color="text.secondary">• Set a competitive base price; dynamic pricing applies later.</Typography>
                  <Typography variant="body2" color="text.secondary">• Blocks seats to reserve for staff or special use.</Typography>
                </Stack>
              </CardContent>
            </Card>
          </Stack>
        </Grid>
      </Grid>

      <Snackbar open={snack.open} autoHideDuration={2800} onClose={()=> setSnack((s: { open: boolean; message: string; severity: 'success'|'error'|'info' })=> ({ ...s, open: false }))} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        <Alert onClose={()=> setSnack((s: { open: boolean; message: string; severity: 'success'|'error'|'info' })=> ({ ...s, open: false }))} severity={snack.severity} variant="filled" sx={{ width: '100%' }}>
          {snack.message}
        </Alert>
      </Snackbar>
    </Box>
  )
}

