import { Card, CardActions, CardContent, Chip, Stack, Typography, Button, Box, IconButton, Tooltip, Divider } from '@mui/material'
import { alpha, lighten } from '@mui/material/styles'
import DirectionsBusIcon from '@mui/icons-material/DirectionsBus'
import TrainIcon from '@mui/icons-material/Train'
import FlightIcon from '@mui/icons-material/Flight'
import DirectionsBoatIcon from '@mui/icons-material/DirectionsBoat'
import ScheduleIcon from '@mui/icons-material/Schedule'
import PlaceIcon from '@mui/icons-material/Place'
import EventSeatIcon from '@mui/icons-material/EventSeat'
import PriceChangeIcon from '@mui/icons-material/PriceChange'
import EditIcon from '@mui/icons-material/Edit'
import DeleteIcon from '@mui/icons-material/Delete'
import ArrowRightAltIcon from '@mui/icons-material/ArrowRightAlt'

function getModeIcon(mode?: string) {
  switch (mode) {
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

function getStatusColor(status?: string) {
  if (!status) return 'default'
  const s = status.toLowerCase()
  if (s === 'active' || s === 'live' || s === 'published') return 'success'
  if (s === 'draft') return 'default'
  if (s === 'paused') return 'warning'
  if (s === 'cancelled' || s === 'inactive') return 'error'
  return 'default'
}

function formatDate(value?: string | null) {
  if (!value) return '-'
  try {
    const d = new Date(value)
    return `${d.toLocaleDateString()} ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
  } catch {
    return String(value)
  }
}

function formatDuration(start?: string, end?: string) {
  if (!start || !end) return '-'
  const a = new Date(start).getTime()
  const b = new Date(end).getTime()
  const ms = Math.max(0, b - a)
  const hours = Math.floor(ms / (1000 * 60 * 60))
  const minutes = Math.floor((ms % (1000 * 60 * 60)) / (1000 * 60))
  return `${hours}h ${minutes}m`
}

function formatTime(value?: string | null) {
  if (!value) return '-'
  try {
    const d = new Date(value)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return String(value)
  }
}

function formatDay(value?: string | null) {
  if (!value) return '-'
  try {
    const d = new Date(value)
    return d.toLocaleDateString([], { weekday: 'short', day: '2-digit', month: 'short' })
  } catch {
    return String(value)
  }
}

export default function ProviderServiceCard({ service, onView, onEdit, onDelete }: { service: any, onView?: () => void, onEdit?: () => void, onDelete?: () => void }) {
  const totalSeats = (service?.seat_rows || 0) * (service?.seat_cols || 0)
  const stopsCount = Array.isArray(service?.stops) ? service.stops.length : 0
  const mode = String(service?.mode || '').toLowerCase()
  const departAt = service?.depart_at as string | undefined
  const arriveAt = service?.arrive_at as string | undefined
  const sameDay = !!(departAt && arriveAt && new Date(departAt).toDateString() === new Date(arriveAt).toDateString())

  const modeGradient = (t: import('@mui/material/styles').Theme) => {
    const p = t.palette
    switch (mode) {
      case 'bus':
        return `linear-gradient(135deg, ${p.primary.main} 0%, ${lighten(p.primary.main, 0.2)} 40%, ${p.secondary.main} 100%)`
      case 'train':
        return `linear-gradient(135deg, ${p.success.main} 0%, ${lighten(p.success.main, 0.2)} 40%, ${p.primary.main} 100%)`
      case 'flight':
        return `linear-gradient(135deg, ${p.info.main || '#00bcd4'} 0%, ${lighten(p.info.main || '#00bcd4', 0.2)} 40%, ${p.primary.main} 100%)`
      case 'ferry':
        return `linear-gradient(135deg, ${p.secondary.main} 0%, ${lighten(p.secondary.main, 0.2)} 40%, ${p.primary.main} 100%)`
      default:
        return `linear-gradient(135deg, ${p.primary.main} 0%, ${lighten(p.primary.main, 0.2)} 40%, ${p.secondary.main} 100%)`
    }
  }

  return (
    <Card sx={{
      borderRadius: 4,
      overflow: 'hidden',
      position: 'relative',
      border: (t: import('@mui/material/styles').Theme) => `1px solid ${alpha(t.palette.primary.main, 0.15)}`,
      boxShadow: (t: import('@mui/material/styles').Theme) => `0 10px 30px ${alpha(t.palette.primary.main, 0.12)}`,
      transition: 'box-shadow .25s ease, transform .25s ease',
      '&:hover': {
        boxShadow: (t: import('@mui/material/styles').Theme) => `0 18px 48px ${alpha(t.palette.primary.main, 0.22)}`,
        transform: 'translateY(-4px)'
      }
    }}>
      <Box sx={{
        position: 'relative',
        px: { xs: 2, sm: 3 },
        py: 2.5,
        color: '#fff',
        background: (t: import('@mui/material/styles').Theme) => modeGradient(t),
      }}>
        <Box sx={{
          position: 'absolute', inset: 0,
          backgroundImage: (_t: unknown) => `radial-gradient(circle at 20% -10%, ${alpha('#fff', 0.18)} 0, transparent 40%),
            radial-gradient(circle at 80% 120%, ${alpha('#fff', 0.12)} 0, transparent 40%)`,
        }} />
        <Stack direction="row" spacing={2} alignItems="center" sx={{ position: 'relative' }}>
          <Box sx={{
            width: 56, height: 56, borderRadius: 2,
            bgcolor: (_t: unknown) => alpha('#000', 0.15),
            border: (_t: unknown) => `1px solid ${alpha('#fff', 0.25)}`,
            display: 'grid', placeItems: 'center',
            boxShadow: 'inset 0 0 0 1px rgba(255,255,255,0.06)'
          }}>
            {getModeIcon(service?.mode)}
          </Box>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ xs: 'flex-start', sm: 'center' }}>
              <Typography variant="h6" sx={{ fontWeight: 800, letterSpacing: 0.2, display: 'flex', alignItems: 'center', gap: 1 }}>
                {service?.origin}
                <ArrowRightAltIcon sx={{ fontSize: 24 }} />
                {service?.destination}
              </Typography>
              <Chip size="small" label={service?.status || 'draft'} color={getStatusColor(service?.status) as any} sx={{ bgcolor: (_t: unknown)=> alpha('#000', 0.15), color: '#fff', borderColor: alpha('#fff', 0.35) }} variant="outlined" />
            </Stack>
            <Typography variant="body2" sx={{ opacity: 0.95, mt: 0.25 }}>
              {formatTime(departAt)} — {formatTime(arriveAt)} ({formatDuration(departAt, arriveAt)})
            </Typography>
          </Box>
          <Box sx={{ textAlign: 'right' }}>
            <Typography variant="overline" sx={{ opacity: 0.9 }}>Base fare</Typography>
            <Stack direction="row" spacing={1} alignItems="baseline" justifyContent="flex-end">
              <Typography variant="h5" sx={{ fontWeight: 900 }}>₹{service?.base_price ?? 0}</Typography>
              <Typography color="rgba(255,255,255,0.9)">/ seat</Typography>
            </Stack>
          </Box>
        </Stack>
      </Box>
      <CardContent>
        <Typography variant="body2" color="text.secondary">
          {String(service?.mode || '').toUpperCase()} • {totalSeats} seats{stopsCount > 0 ? ` • ${stopsCount} stops` : ''}
        </Typography>
      </CardContent>
      <Divider />
      <CardActions sx={{ px: 2, py: 1.5, justifyContent: 'space-between' }}>
        <Stack direction="row" spacing={1}>
          <Button variant="contained" onClick={onView}>View</Button>
          <Button variant="outlined" startIcon={<EditIcon />} onClick={onEdit}>Edit</Button>
        </Stack>
        <Tooltip title="Delete service">
          <IconButton color="error" onClick={onDelete}>
            <DeleteIcon />
          </IconButton>
        </Tooltip>
      </CardActions>
    </Card>
  )
}


