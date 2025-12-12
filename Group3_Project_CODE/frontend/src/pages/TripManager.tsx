import React, { useEffect, useMemo, useState } from 'react'
import { getToken } from '../lib/api'
import {
  Alert,
  Badge,
  Box,
  Button,
  Card,
  CardActions,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Fab,
  Grid,
  IconButton,
  InputAdornment,
  MenuItem,
  Select,
  Skeleton,
  Snackbar,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
} from '@mui/material'
import SearchIcon from '@mui/icons-material/Search'
import FilterAltIcon from '@mui/icons-material/FilterAlt'
import SortIcon from '@mui/icons-material/Sort'
import EditIcon from '@mui/icons-material/Edit'
import DeleteIcon from '@mui/icons-material/Delete'
import AddIcon from '@mui/icons-material/Add'
import DirectionsBusIcon from '@mui/icons-material/DirectionsBus'
import TrainIcon from '@mui/icons-material/Train'
import FlightIcon from '@mui/icons-material/Flight'
import DirectionsBoatIcon from '@mui/icons-material/DirectionsBoat'
import AccessTimeIcon from '@mui/icons-material/AccessTime'
import LocalOfferIcon from '@mui/icons-material/LocalOffer'

export default function TripManager() {
  const [services, setServices] = useState<any[]>([])
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [modeFilter, setModeFilter] = useState<string[]>([])
  const [sortKey, setSortKey] = useState<'depart' | 'price'>('depart')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  const [editItem, setEditItem] = useState<any | null>(null)
  const [deleteItem, setDeleteItem] = useState<any | null>(null)
  const [snack, setSnack] = useState<{ open: boolean, message: string, severity: 'success' | 'error' | 'info' }>({ open: false, message: '', severity: 'success' })

  const base = (import.meta as any).env.VITE_API_BASE || 'http://localhost:8080'
  const headers = { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + getToken() }

  const load = async () => {
    setIsLoading(true)
    try {
      const res = await fetch(base + '/api/v1/services/mine', { headers })
      if (res.ok) {
        const data = await res.json()
        setServices(Array.isArray(data) ? data : [])
      }
    } finally {
      setIsLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const derived = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    const filtered = services.filter((s: any) => {
      const matchesQuery = !q || [s.origin, s.destination, s.id].some((v: any) => String(v || '').toLowerCase().includes(q))
      const matchesMode = modeFilter.length === 0 || modeFilter.includes((s.mode || '').toLowerCase())
      return matchesQuery && matchesMode
    })
    const withPrice = filtered.map((s: any) => ({
      ...s,
      _priceNow: s.segment_price ?? (s.dynamic_price ?? s.base_price)
    }))
    const sorted = [...withPrice].sort((a: any, b: any) => {
      if (sortKey === 'price') {
        const av = Number(a._priceNow || 0)
        const bv = Number(b._priceNow || 0)
        return sortDir === 'asc' ? av - bv : bv - av
      }
      const ad = new Date(a.depart_at).getTime() || 0
      const bd = new Date(b.depart_at).getTime() || 0
      return sortDir === 'asc' ? ad - bd : bd - ad
    })
    return {
      list: sorted,
      stats: {
        total: services.length,
        shown: sorted.length,
        upcoming: services.filter((s: any) => new Date(s.depart_at).getTime() > Date.now()).length,
        avgPrice: (() => {
          const arr = services.map((s: any) => s.segment_price ?? (s.dynamic_price ?? s.base_price)).filter((n: any) => typeof n === 'number')
          if (arr.length === 0) return 0
          return Math.round(arr.reduce((a: number, b: number) => a + b, 0) / arr.length)
        })(),
      }
    }
  }, [services, searchQuery, modeFilter, sortKey, sortDir])

  const handleSave = async () => {
    if (!editItem) return
    const { id, origin, destination, base_price } = editItem
    try {
      const res = await fetch(base + '/api/v1/services/' + id, {
        method: 'PATCH',
        headers,
        body: JSON.stringify({ origin, destination, base_price })
      })
      if (res.ok) {
        setSnack({ open: true, message: 'Trip updated', severity: 'success' })
        setEditItem(null)
        load()
      } else {
        setSnack({ open: true, message: 'Update failed', severity: 'error' })
      }
    } catch {
      setSnack({ open: true, message: 'Network error', severity: 'error' })
    }
  }

  const handleDelete = async () => {
    if (!deleteItem) return
    try {
      const res = await fetch(base + '/api/v1/services/' + deleteItem.id, { method: 'DELETE', headers })
      if (res.ok) {
        setSnack({ open: true, message: 'Trip deleted', severity: 'success' })
        setDeleteItem(null)
        load()
      } else {
        setSnack({ open: true, message: 'Delete failed', severity: 'error' })
      }
    } catch {
      setSnack({ open: true, message: 'Network error', severity: 'error' })
    }
  }

  return (
    <Box>
      <Box sx={{ mb: 2, p: { xs: 2, sm: 3 }, borderRadius: 3, backgroundImage: (t: any)=> t.palette.mode==='light' ? 'linear-gradient(135deg, #e3f2fd, #ede7f6)' : 'linear-gradient(135deg, #0b1220, #111827)' }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ xs: 'flex-start', sm: 'center' }} justifyContent="space-between">
          <Stack spacing={0.5}>
            <Typography variant="h5" sx={{ fontWeight: 800 }}>Trip Manager</Typography>
            <Stack direction="row" spacing={1}>
              <Chip label={`Total ${derived.stats.total}`} color="primary" variant="filled" />
              <Chip label={`Shown ${derived.stats.shown}`} variant="outlined" />
              <Chip label={`Upcoming ${derived.stats.upcoming}`} variant="outlined" />
              <Chip label={`Avg ₹${derived.stats.avgPrice}`} icon={<LocalOfferIcon />} variant="outlined" />
            </Stack>
          </Stack>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ xs: 'stretch', sm: 'center' }} sx={{ width: { xs: '100%', sm: 'auto' } }}>
            <TextField
              placeholder="Search origin, destination, ID"
              size="small"
              value={searchQuery}
              onChange={(e)=> setSearchQuery(e.target.value)}
              InputProps={{ startAdornment: (<InputAdornment position="start"><SearchIcon /></InputAdornment>) }}
            />
            <ToggleButtonGroup size="small" value={modeFilter} onChange={(e, v)=> setModeFilter(v)} aria-label="mode filter" sx={{ flexWrap: 'wrap' }}>
              <ToggleButton value="bus" aria-label="bus"><DirectionsBusIcon fontSize="small" /></ToggleButton>
              <ToggleButton value="train" aria-label="train"><TrainIcon fontSize="small" /></ToggleButton>
              <ToggleButton value="flight" aria-label="flight"><FlightIcon fontSize="small" /></ToggleButton>
              <ToggleButton value="ferry" aria-label="ferry"><DirectionsBoatIcon fontSize="small" /></ToggleButton>
            </ToggleButtonGroup>
            <Stack direction="row" spacing={1} alignItems="center">
              <Chip icon={<FilterAltIcon />} label="Filters" variant="outlined" />
              <Chip icon={<SortIcon />} label="Sort" variant="outlined" />
              <Select size="small" value={sortKey} onChange={(e)=> setSortKey(e.target.value as any)}>
                <MenuItem value="depart">Departure</MenuItem>
                <MenuItem value="price">Price</MenuItem>
              </Select>
              <ToggleButtonGroup size="small" exclusive value={sortDir} onChange={(e, v)=> v && setSortDir(v)}>
                <ToggleButton value="asc">Asc</ToggleButton>
                <ToggleButton value="desc">Desc</ToggleButton>
              </ToggleButtonGroup>
            </Stack>
          </Stack>
        </Stack>
      </Box>

      {isLoading ? (
        <Grid container spacing={2}>
          {Array.from({ length: 6 }).map((_, i) => (
            <Grid item xs={12} md={6} key={i}>
              <Card sx={{ borderRadius: 3 }}>
                <Skeleton variant="rectangular" height={80} sx={{ borderTopLeftRadius: 12, borderTopRightRadius: 12 }} />
                <CardContent>
                  <Skeleton width="60%" />
                  <Skeleton width="40%" />
                  <Skeleton width="80%" />
                </CardContent>
                <CardActions>
                  <Skeleton variant="rectangular" width={120} height={36} />
                </CardActions>
              </Card>
            </Grid>
          ))}
        </Grid>
      ) : derived.list.length === 0 ? (
        <Box sx={{ py: 8, textAlign: 'center' }}>
          <Typography variant="h6" sx={{ fontWeight: 700, mb: 1 }}>No trips match your filters</Typography>
          <Typography color="text.secondary">Try adjusting filters or add a new service.</Typography>
          <Button href="/provider/service" variant="contained" startIcon={<AddIcon />} sx={{ mt: 2 }}>Add Service</Button>
        </Box>
      ) : (
        <Grid container spacing={2}>
          {derived.list.map((t: any) => {
            const departDate = new Date(t.depart_at)
            const arriveDate = new Date(t.arrive_at)
            const priceNow: number = t.segment_price ?? (t.dynamic_price ?? t.base_price)
            const hasDiscount: boolean = !!t.dynamic_price && t.dynamic_price !== t.base_price
            const totalSeats: number = (t.seat_rows || 0) * (t.seat_cols || 0)
            return (
              <Grid item xs={12} md={6} key={t.id}>
                <Card sx={{ transition: 'box-shadow .2s, transform .2s', '&:hover': { boxShadow: 6, transform: 'translateY(-2px)' }, borderRadius: 3 }}>
                  <Box sx={{ p: 2, borderBottom: '1px solid', borderColor: 'divider', borderTopLeftRadius: 12, borderTopRightRadius: 12, backgroundImage: (th: any)=> th.palette.mode==='light' ? 'linear-gradient(180deg, #ffffff, #f7fafc)' : 'linear-gradient(180deg, #0b1220, #0f172a)' }}>
                    <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ xs: 'flex-start', sm: 'center' }}>
                      <Box sx={{ bgcolor: 'primary.main', color: 'primary.contrastText', width: 44, height: 44, borderRadius: 2, display: 'grid', placeItems: 'center', flexShrink: 0 }}>
                        {modeIcon(t.mode)}
                      </Box>
                      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                        <Typography variant="h6" sx={{ fontWeight: 800, lineHeight: 1.2, mb: 0.5 }} noWrap>
                          {t.origin} → {t.destination}
                        </Typography>
                        <Stack direction="row" spacing={1} alignItems="center" sx={{ color: 'text.secondary' }}>
                          <AccessTimeIcon fontSize="small" />
                          <Typography variant="body2">{formatTime(departDate)} – {formatTime(arriveDate)}</Typography>
                          <Chip size="small" variant="outlined" label={(t.mode||'').toUpperCase()} />
                          <Chip size="small" label={`${totalSeats} seats`} />
                        </Stack>
                      </Box>
                      <Stack alignItems={{ xs: 'flex-start', sm: 'flex-end' }}>
                        <Stack direction="row" spacing={1} alignItems="baseline">
                          <Typography variant="h5" sx={{ fontWeight: 800 }}>₹{priceNow}</Typography>
                          {hasDiscount && (
                            <Tooltip title="Base price">
                              <Typography color="text.secondary" sx={{ textDecoration: 'line-through' }}>₹{t.base_price}</Typography>
                            </Tooltip>
                          )}
                        </Stack>
                      </Stack>
                    </Stack>
                  </Box>

                  <CardContent>
                    <Grid container spacing={2}>
                      <Grid item xs={12} md={8}>
                        <Stack spacing={1}>
                          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                            <Chip label={`ID ${String(t.id).slice(0, 8)}`} variant="outlined" />
                            <Chip label={`Base ₹${t.base_price}`} color="primary" variant="outlined" />
                            {!!t.dynamic_price && t.dynamic_price !== t.base_price && (
                              <Chip size="small" color="secondary" label="Dynamic price" />
                            )}
                          </Stack>
                        </Stack>
                      </Grid>
                      <Grid item xs={12} md={4}>
                        <Stack alignItems={{ xs: 'flex-start', md: 'flex-end' }} spacing={0.5}>
                          <Typography color="text.secondary">Departs: {departDate.toLocaleString()}</Typography>
                          <Typography color="text.secondary">Arrives: {arriveDate.toLocaleString()}</Typography>
                        </Stack>
                      </Grid>
                    </Grid>
                    <Divider sx={{ my: 2 }} />
                    <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ xs: 'flex-start', sm: 'center' }}>
                      <Badge color="secondary" badgeContent={t.stops?.length || 0} showZero>
                        <Chip label="Stops" variant="outlined" />
                      </Badge>
                      <Chip label={`Seats ${totalSeats}`} variant="outlined" />
                    </Stack>
                  </CardContent>

                  <CardActions sx={{ justifyContent: 'space-between', px: 2, pb: 2 }}>
                    <Typography variant="body2" color="text.secondary">Trip: {String(t.id).slice(0, 8)}</Typography>
                    <Stack direction="row" spacing={1}>
                      <Button href={`/trip?id=${t.id}`} variant="text">View</Button>
                      <Button startIcon={<EditIcon />} variant="outlined" onClick={()=> setEditItem({ id: t.id, origin: t.origin, destination: t.destination, base_price: t.base_price })}>Edit</Button>
                      <Button startIcon={<DeleteIcon />} color="error" onClick={()=> setDeleteItem(t)}>Delete</Button>
                    </Stack>
                  </CardActions>
                </Card>
              </Grid>
            )
          })}
        </Grid>
      )}

      <Fab color="primary" href="/provider/service" sx={{ position: 'fixed', bottom: 24, right: 24 }}>
        <AddIcon />
      </Fab>

      <Dialog open={!!editItem} onClose={()=> setEditItem(null)} fullWidth maxWidth="sm">
        <DialogTitle>Edit trip</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField label="Origin" value={editItem?.origin || ''} onChange={(e)=> setEditItem((p: any)=> ({ ...p, origin: e.target.value }))} />
            <TextField label="Destination" value={editItem?.destination || ''} onChange={(e)=> setEditItem((p: any)=> ({ ...p, destination: e.target.value }))} />
            <TextField label="Base price" type="number" value={editItem?.base_price ?? 0} onChange={(e)=> setEditItem((p: any)=> ({ ...p, base_price: Number(e.target.value) }))} />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={()=> setEditItem(null)}>Cancel</Button>
          <Button variant="contained" onClick={handleSave}>Save</Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!deleteItem} onClose={()=> setDeleteItem(null)} fullWidth maxWidth="xs">
        <DialogTitle>Delete trip?</DialogTitle>
        <DialogContent>
          <Typography>Are you sure you want to delete <strong>{deleteItem?.origin} → {deleteItem?.destination}</strong>?</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={()=> setDeleteItem(null)}>Cancel</Button>
          <Button color="error" variant="contained" onClick={handleDelete}>Delete</Button>
        </DialogActions>
      </Dialog>

      <Snackbar open={snack.open} autoHideDuration={2500} onClose={()=> setSnack((s)=> ({ ...s, open: false }))} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        <Alert elevation={6} variant="filled" onClose={()=> setSnack((s)=> ({ ...s, open: false }))} severity={snack.severity} sx={{ width: '100%' }}>
          {snack.message}
        </Alert>
      </Snackbar>
    </Box>
  )
}

function modeIcon(mode?: string) {
  switch ((mode || '').toLowerCase()) {
    case 'bus':
      return <DirectionsBusIcon />
    case 'train':
      return <TrainIcon />
    case 'flight':
      return <FlightIcon />
    case 'ferry':
      return <DirectionsBoatIcon />
    default:
      return <DirectionsBusIcon />
  }
}

function formatTime(d: Date): string {
  try {
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return '-'
  }
}

