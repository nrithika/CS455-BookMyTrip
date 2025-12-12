import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Avatar, Box, Button, Card, CardActions, CardContent, Chip, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle, Grid, IconButton, InputAdornment, MenuItem, Select, Skeleton, Stack, TextField, Tooltip, Typography, Alert } from '@mui/material'
import AddBoxIcon from '@mui/icons-material/AddBox'
import TrendingUpIcon from '@mui/icons-material/TrendingUp'
import EventAvailableIcon from '@mui/icons-material/EventAvailable'
import PaymentsIcon from '@mui/icons-material/Payments'
import CancelPresentationIcon from '@mui/icons-material/CancelPresentation'
import EditIcon from '@mui/icons-material/Edit'
import DeleteIcon from '@mui/icons-material/Delete'
import RefreshIcon from '@mui/icons-material/Refresh'
import TuneIcon from '@mui/icons-material/Tune'
import DashboardIcon from '@mui/icons-material/Dashboard'
import SearchIcon from '@mui/icons-material/Search'
import WarningAmberIcon from '@mui/icons-material/WarningAmber'
import PageHeader from '../components/PageHeader'
import ProviderServiceCard from '../components/ProviderServiceCard'
import SeatGrid from '../components/SeatGrid'

export default function ProviderHome() {
  const navigate = useNavigate()
  const { logout } = useAuth()
  const [services, setServices] = useState<any[]>([])
  const [metrics, setMetrics] = useState<{ active_services: number, bookings: number, revenue: number, cancelled: number } | null>(null)
  const [detail, setDetail] = useState<any | null>(null)
  const [editing, setEditing] = useState<any | null>(null)
  const [fraudAlerts, setFraudAlerts] = useState<{ id: number; booking_ref?: string; severity: string; title: string; body: string; created_at?: string }[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [deleteDialogOpen, setDeleteDialogOpen] = useState<boolean>(false)
  const [deleteConfirmText, setDeleteConfirmText] = useState<string>('')
  const [deleteError, setDeleteError] = useState<string>('')
  const [deleting, setDeleting] = useState<boolean>(false)

  // Filters & sorting
  const [q, setQ] = useState<string>('')
  const [modeFilter, setModeFilter] = useState<string>('all') // all | bus | train | flight | ferry
  const [statusFilter, setStatusFilter] = useState<string>('all') // all | draft | active | paused | cancelled
  const [sortBy, setSortBy] = useState<string>('depart') // depart | price

  const load = async () => {
    setLoading(true)
    try {
      const [m, s] = await Promise.all([api.providerMetrics(), api.listMyServices()])
      setMetrics(m)
      setServices(s)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])
  useEffect(() => {
    const loadAlerts = async () => {
      try { setFraudAlerts(await api.aiFraudAlerts()) } catch {}
    }
    loadAlerts()
  }, [])

  const seatsInventory = useMemo(() => services.reduce((sum: number, s: any) => sum + (s.seat_rows * s.seat_cols), 0), [services])

  const filteredServices = useMemo(() => {
    const term = q.trim().toLowerCase()
    let list = services.filter((s: any) => {
      const matchesText = !term || `${s.origin} ${s.destination} ${s.mode}`.toLowerCase().includes(term)
      const matchesMode = modeFilter === 'all' || String(s.mode || '').toLowerCase() === modeFilter
      const matchesStatus = statusFilter === 'all' || String(s.status || '').toLowerCase() === statusFilter
      return matchesText && matchesMode && matchesStatus
    })
    if (sortBy === 'depart') {
      list = list.sort((a: any, b: any) => new Date(a.depart_at).getTime() - new Date(b.depart_at).getTime())
    } else if (sortBy === 'price') {
      list = list.sort((a: any, b: any) => (a.base_price || 0) - (b.base_price || 0))
    }
    return list
  }, [services, q, modeFilter, statusFilter, sortBy])

  const saveEdits = async () => {
    if (!editing) return
    const { id, ...rest } = editing
    await api.updateService(id, rest)
    setEditing(null)
    setDetail(null)
    await load()
  }
  const deleteService = async (id: string) => {
    await api.deleteService(id)
    setDetail(null)
    await load()
  }

  const handleDeleteAccount = async () => {
    if (deleteConfirmText !== 'DELETE') {
      setDeleteError('Please type "DELETE" to confirm')
      return
    }
    setDeleteError('')
    setDeleting(true)
    try {
      await api.providerDeleteAccount()
      logout()
      navigate('/', { replace: true })
    } catch (error: any) {
      setDeleteError(error.message || 'Failed to delete account')
      setDeleting(false)
    }
  }

  const handleOpenDeleteDialog = () => {
    setDeleteDialogOpen(true)
    setDeleteConfirmText('')
    setDeleteError('')
  }

  const handleCloseDeleteDialog = () => {
    setDeleteDialogOpen(false)
    setDeleteConfirmText('')
    setDeleteError('')
    setDeleting(false)
  }

  return (
    <Box>
      <PageHeader
        title="Provider Dashboard"
        subtitle="Operate services, track performance, and respond faster"
        actions={
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
            <Button variant="contained" startIcon={<AddBoxIcon />} onClick={()=> navigate('/provider/service')}>Add Service</Button>
            <Button variant="outlined" startIcon={<DashboardIcon />} onClick={()=> navigate('/provider/trips')}>Trip Manager</Button>
            <Button variant="outlined" startIcon={<EditIcon />} onClick={()=> navigate('/provider/profile')}>Profile</Button>
            <Button variant="outlined" startIcon={<RefreshIcon />} onClick={load}>Refresh</Button>
            <Button variant="outlined" color="error" startIcon={<WarningAmberIcon />} onClick={handleOpenDeleteDialog}>Delete Account</Button>
          </Stack>
        }
      />

      <Grid container spacing={2} sx={{ mb: 3 }}>
        {[{ k: 'active_services', label: 'Active Services', icon: <TrendingUpIcon />, color: 'primary', format: (v: any)=> v },
          { k: 'bookings', label: 'Bookings', icon: <EventAvailableIcon />, color: 'success', format: (v: any)=> v },
          { k: 'revenue', label: 'Revenue', icon: <PaymentsIcon />, color: 'warning', format: (v: any)=> `₹${Number(v||0).toLocaleString()}` },
          { k: 'cancelled', label: 'Cancelled', icon: <CancelPresentationIcon />, color: 'error', format: (v: any)=> v }].map((m: any, idx: number) => (
          <Grid item xs={12} md={3} key={idx}>
            {loading ? (
              <Skeleton variant="rounded" height={92} sx={{ borderRadius: 3 }} />
            ) : (
              <Card sx={{ p: 2, borderRadius: 3, transition: 'all .2s ease', '&:hover': { transform: 'translateY(-2px)', boxShadow: 6 } }}>
                <Stack direction="row" spacing={2} alignItems="center">
                  <Avatar sx={{ bgcolor: `${m.color}.main` as any }}>{m.icon}</Avatar>
                  <Box>
                    <Typography variant="overline" color="text.secondary">{m.label}</Typography>
                    <Typography variant="h5">{m.format((metrics as any)?.[m.k] ?? 0)}</Typography>
                  </Box>
                </Stack>
              </Card>
            )}
          </Grid>
        ))}
      </Grid>

      <Card sx={{ mb: 2, borderRadius: 3, p: 2 }}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} alignItems={{ xs: 'stretch', md: 'center' }}>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ flex: 1 }}>
            <TextField fullWidth placeholder="Search by origin, destination, or mode" value={q} onChange={(e)=> setQ(e.target.value)} InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon /></InputAdornment> }} />
            <Select value={modeFilter} onChange={(e)=> setModeFilter(String(e.target.value))} displayEmpty size="small" sx={{ minWidth: 160 }}>
              <MenuItem value="all"><em>All modes</em></MenuItem>
              <MenuItem value="bus">Bus</MenuItem>
              <MenuItem value="train">Train</MenuItem>
              <MenuItem value="flight">Flight</MenuItem>
              <MenuItem value="ferry">Ferry</MenuItem>
            </Select>
            <Select value={statusFilter} onChange={(e)=> setStatusFilter(String(e.target.value))} displayEmpty size="small" sx={{ minWidth: 160 }}>
              <MenuItem value="all"><em>All status</em></MenuItem>
              <MenuItem value="draft">Draft</MenuItem>
              <MenuItem value="active">Active</MenuItem>
              <MenuItem value="paused">Paused</MenuItem>
              <MenuItem value="cancelled">Cancelled</MenuItem>
            </Select>
          </Stack>
          <Stack direction="row" spacing={1}>
            <Select value={sortBy} onChange={(e)=> setSortBy(String(e.target.value))} size="small" startAdornment={<InputAdornment position="start"><TuneIcon /></InputAdornment>}>
              <MenuItem value="depart">Sort by departure</MenuItem>
              <MenuItem value="price">Sort by price</MenuItem>
            </Select>
          </Stack>
        </Stack>
      </Card>

      <Typography variant="h6" sx={{ mb: 1.5 }}>Manage Services</Typography>
      <Grid container spacing={2.5}>
        {loading ? (
          Array.from({ length: 6 }).map((_x, i) => (
            <Grid item xs={12} sm={6} lg={4} key={i}>
              <Skeleton variant="rounded" height={220} sx={{ borderRadius: 3 }} />
            </Grid>
          ))
        ) : filteredServices.length === 0 ? (
          <Grid item xs={12}>
            <Card variant="outlined" sx={{ borderRadius: 3 }}>
              <CardContent>
                <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ xs: 'flex-start', sm: 'center' }}>
                  <Box sx={{ flex: 1 }}>
                    <Typography variant="h6">No services match your filters</Typography>
                    <Typography color="text.secondary">Try adjusting filters or create a new service.</Typography>
                  </Box>
                  <Button variant="contained" startIcon={<AddBoxIcon />} onClick={()=> navigate('/provider/service')}>Create service</Button>
                </Stack>
              </CardContent>
            </Card>
          </Grid>
        ) : (
          filteredServices.map((s: any) => (
            <Grid item xs={12} sm={6} lg={4} key={s.id}>
              <ProviderServiceCard
                service={s}
                onView={async ()=> {
                  try {
                    const full = await api.getService(s.id)
                    setDetail(full)
                    setEditing(null)
                  } catch (e) {
                    setDetail(s)
                    setEditing(null)
                  }
                }}
                onEdit={async ()=> {
                  try {
                    const full = await api.getService(s.id)
                    setDetail(full)
                    setEditing(full)
                  } catch (e) {
                    setDetail(s)
                    setEditing(s)
                  }
                }}
                onDelete={()=> deleteService(s.id)}
              />
            </Grid>
          ))
        )}
      </Grid>

      {/* Fraud alerts */}
      <Typography variant="h6" sx={{ mt: 4, mb: 1.5 }}>AI Fraud Alerts</Typography>
      <Grid container spacing={2.5}>
        {fraudAlerts.length === 0 && (
          <Grid item xs={12}>
            <Card variant="outlined" sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography color="text.secondary">No recent fraud alerts.</Typography>
              </CardContent>
            </Card>
          </Grid>
        )}
        {fraudAlerts.map((a) => (
          <Grid item xs={12} md={6} key={a.id}>
            <Card sx={{ borderLeft: (t)=> `6px solid ${a.severity==='high'?t.palette.error.main:a.severity==='medium'?t.palette.warning.main:t.palette.info.main}` }}>
              <CardContent>
                <Stack spacing={1}>
                  <Stack direction="row" spacing={1} alignItems="center">
                    <Chip size="small" color={a.severity==='high'?'error':a.severity==='medium'?'warning':'info'} label={a.severity.toUpperCase()} />
                    {a.booking_ref ? <Chip size="small" variant="outlined" label={a.booking_ref} /> : null}
                  </Stack>
                  <Typography fontWeight={700}>{a.title}</Typography>
                  <Typography color="text.secondary">{a.body}</Typography>
                </Stack>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      <Dialog fullWidth maxWidth="md" open={!!detail} onClose={()=> { setDetail(null); setEditing(null) }}>
        {detail && (
          <>
            <DialogTitle sx={{
              color: '#fff',
              background: (t)=> `linear-gradient(135deg, ${t.palette.primary.main} 0%, ${t.palette.secondary.main} 100%)`,
              pb: 2,
            }}>
              <Stack spacing={1}>
                <Stack direction="row" spacing={1} alignItems="center">
                  <Typography variant="h6" sx={{ fontWeight: 800 }}>{detail.origin} → {detail.destination}</Typography>
                  <Chip size="small" label={(detail.status || 'draft').toUpperCase()} sx={{ bgcolor: 'rgba(0,0,0,0.15)', color: '#fff' }} />
                  <Box sx={{ ml: 'auto' }}>
                    <Tooltip title="Edit">
                      <IconButton sx={{ color: '#fff' }} onClick={()=> setEditing(detail)}><EditIcon /></IconButton>
                    </Tooltip>
                    <Tooltip title="Delete">
                      <IconButton sx={{ color: 'rgba(255,255,255,0.9)' }} color="error" onClick={()=> deleteService(detail.id)}><DeleteIcon /></IconButton>
                    </Tooltip>
                  </Box>
                </Stack>
                <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
                  <Chip size="small" label={`Mode • ${String(detail.mode || '').toUpperCase()}`} sx={{ bgcolor: 'rgba(0,0,0,0.15)', color: '#fff' }} />
                  <Chip size="small" label={`Base • ₹${detail.base_price}`} sx={{ bgcolor: 'rgba(0,0,0,0.15)', color: '#fff' }} />
                  <Chip size="small" label={`Seats • ${detail.seat_rows * detail.seat_cols}`} sx={{ bgcolor: 'rgba(0,0,0,0.15)', color: '#fff' }} />
                  <Chip size="small" label={`Time • ${new Date(detail.depart_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} — ${new Date(detail.arrive_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`} sx={{ bgcolor: 'rgba(0,0,0,0.15)', color: '#fff' }} />
                </Stack>
              </Stack>
            </DialogTitle>
            <DialogContent dividers>
              <Grid container spacing={2}>
                <Grid item xs={12}>
                  <Card variant="outlined" sx={{ borderRadius: 3 }}>
                    <CardContent>
                      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ xs: 'flex-start', md: 'flex-start' }}>
                        <Box sx={{ flex: 1 }}>
                          <Typography variant="subtitle2" color="text.secondary" gutterBottom>Seat Matrix</Typography>
                          <SeatGrid
                            rows={detail.seat_rows}
                            cols={detail.seat_cols}
                            ownedSeats={detail.occupied_seats || []}
                            selected={[]}
                            onToggle={()=>{}}
                          />
                        </Box>
                        <Box sx={{ minWidth: 220 }}>
                          <Typography variant="subtitle2" color="text.secondary" gutterBottom>Legend</Typography>
                          <Stack spacing={1}>
                            <Stack direction="row" spacing={1} alignItems="center">
                              <Box sx={{ width: 16, height: 16, bgcolor: (t)=> t.palette.mode==='light'?'#e0e0e0':'#374151', borderRadius: .5, border: (t)=> `1px solid ${t.palette.divider}` }} />
                              <Typography variant="caption">Available</Typography>
                            </Stack>
                            <Stack direction="row" spacing={1} alignItems="center">
                              <Box sx={{ width: 16, height: 16, bgcolor: (t)=> t.palette.mode==='light'?'#ef9a9a':'#7f1d1d', borderRadius: .5, border: (t)=> `1px solid ${t.palette.divider}` }} />
                              <Typography variant="caption">Booked</Typography>
                            </Stack>
                          </Stack>
                        </Box>
                      </Stack>
                    </CardContent>
                  </Card>
                </Grid>
                {editing && (
                  <Grid item xs={12}>
                    <Card variant="outlined" sx={{ borderRadius: 3 }}>
                      <CardContent>
                        <Typography variant="subtitle2" color="text.secondary" gutterBottom>Edit Details</Typography>
                        <Stack direction={{ xs: 'column', md: 'row' }} spacing={1}>
                          <TextField size="small" label="Origin" value={editing.origin} onChange={e=> setEditing({ ...editing, origin: e.target.value })} />
                          <TextField size="small" label="Destination" value={editing.destination} onChange={e=> setEditing({ ...editing, destination: e.target.value })} />
                          <TextField size="small" label="Base Price" type="number" value={editing.base_price} onChange={e=> setEditing({ ...editing, base_price: Number(e.target.value) })} />
                        </Stack>
                        <Stack direction="row" spacing={1} sx={{ mt: 2 }}>
                          <Button variant="contained" onClick={saveEdits}>Save</Button>
                          <Button variant="text" onClick={()=> setEditing(null)}>Cancel</Button>
                        </Stack>
                      </CardContent>
                    </Card>
                  </Grid>
                )}
                <Grid item xs={12}>
                  <Typography variant="subtitle2" color="text.secondary" gutterBottom>Stops</Typography>
                  {(detail.stops || []).length === 0 && (
                    <Typography color="text.secondary">No stops</Typography>
                  )}
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                    {(detail.stops || []).map((st: any, idx: number) => (
                      <Chip key={idx} label={`${st.sequence}. ${st.location}`} variant="outlined" />
                    ))}
                  </Stack>
                </Grid>
              </Grid>
              <CardActions sx={{ mt: 2 }}>
                <Button onClick={()=> { setDetail(null); setEditing(null) }}>Close</Button>
              </CardActions>
            </DialogContent>
          </>
        )}
      </Dialog>

      {/* Delete Account Confirmation Dialog */}
      <Dialog
        open={deleteDialogOpen}
        onClose={handleCloseDeleteDialog}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1, color: 'error.main' }}>
          <WarningAmberIcon />
          Delete Account Permanently
        </DialogTitle>
        <DialogContent>
          <DialogContentText sx={{ mb: 2 }}>
            <Alert severity="error" sx={{ mb: 2 }}>
              <strong>Warning:</strong> This action cannot be undone. Your account will be permanently deleted and you will not be able to log in again.
            </Alert>
            <Typography variant="body2" sx={{ mb: 2 }}>
              This will:
            </Typography>
            <ul>
              <li>Permanently delete your service provider account</li>
              <li>Cancel all upcoming bookings with full refunds (no penalty)</li>
              <li>Send email notifications to customers about cancellations and refunds</li>
              <li>Mark all trips as cancelled</li>
              <li>Delete all reviews and provider notifications</li>
              <li>Prevent you from logging in again</li>
            </ul>
            <Alert severity="info" sx={{ mt: 2, mb: 2 }}>
              <strong>Note:</strong> Cancelled bookings and refund records will be preserved in the system for customer records and audit purposes.
            </Alert>
            <Typography variant="body2" sx={{ mt: 2, fontWeight: 'bold' }}>
              To confirm, please type <strong>DELETE</strong> in the box below:
            </Typography>
          </DialogContentText>
          <TextField
            autoFocus
            fullWidth
            label="Type DELETE to confirm"
            value={deleteConfirmText}
            onChange={(e) => {
              setDeleteConfirmText(e.target.value)
              setDeleteError('')
            }}
            error={!!deleteError}
            helperText={deleteError || 'Type DELETE to confirm deletion'}
            disabled={deleting}
            sx={{ mt: 2 }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={handleCloseDeleteDialog} disabled={deleting}>
            Cancel
          </Button>
          <Button
            onClick={handleDeleteAccount}
            color="error"
            variant="contained"
            disabled={deleting || deleteConfirmText !== 'DELETE'}
            startIcon={<DeleteIcon />}
          >
            {deleting ? 'Deleting...' : 'Delete Account Forever'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

