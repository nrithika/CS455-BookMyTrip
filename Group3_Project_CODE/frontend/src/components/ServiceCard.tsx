import { Card, CardActions, CardContent, Chip, Grid, Stack, Typography, Button, Box, Tooltip, Divider } from '@mui/material'
import { Link as RouterLink } from 'react-router-dom'
import DirectionsBusIcon from '@mui/icons-material/DirectionsBus'
import TrainIcon from '@mui/icons-material/Train'
import FlightIcon from '@mui/icons-material/Flight'
import DirectionsBoatIcon from '@mui/icons-material/DirectionsBoat'
import AccessTimeIcon from '@mui/icons-material/AccessTime'
import LocalOfferIcon from '@mui/icons-material/LocalOffer'

function modeIcon(mode?: string) {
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

export default function ServiceCard({ service }: { service: any }) {
  const priceNow: number = service.segment_price ?? (service.dynamic_price ?? service.base_price)
  const hasDiscount: boolean = !!service.dynamic_price && service.dynamic_price !== service.base_price
  const totalSeats: number = (service.seat_rows || 0) * (service.seat_cols || 0)
  const departDate = new Date(service.depart_at)
  const arriveDate = new Date(service.arrive_at)
  const durationMs = Math.max(0, arriveDate.getTime() - departDate.getTime())
  const durationText = formatDuration(durationMs)
  const stopsCount: number = Array.isArray(service.stops) ? service.stops.length : 0

  return (
    <Card sx={{ transition: 'box-shadow .2s, transform .2s', '&:hover': { boxShadow: 6, transform: 'translateY(-2px)' }, borderRadius: 3 }}>
      <Box sx={{ p: 2, borderBottom: '1px solid', borderColor: 'divider', borderTopLeftRadius: 12, borderTopRightRadius: 12, backgroundImage: (t: any)=> t.palette.mode==='light' ? 'linear-gradient(180deg, #ffffff, #f7fafc)' : 'linear-gradient(180deg, #0b1220, #0f172a)' }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ xs: 'flex-start', sm: 'center' }}>
          <Box sx={{ bgcolor: 'primary.main', color: 'primary.contrastText', width: 44, height: 44, borderRadius: 2, display: 'grid', placeItems: 'center', flexShrink: 0 }}>
            {modeIcon(service.mode)}
          </Box>
          <Box sx={{ flexGrow: 1, minWidth: 0 }}>
            <Typography variant="h6" sx={{ fontWeight: 800, lineHeight: 1.2, mb: 0.5 }} noWrap>
              {service.origin} → {service.destination}
            </Typography>
            <Stack direction="row" spacing={1} alignItems="center" sx={{ color: 'text.secondary' }}>
              <AccessTimeIcon fontSize="small" />
              <Typography variant="body2">{formatTime(departDate)} – {formatTime(arriveDate)} • {durationText}</Typography>
              <Chip size="small" variant="outlined" label={service.mode?.toUpperCase() || 'SERVICE'} />
              <Chip size="small" label={stopsCount === 0 ? 'Direct' : `${stopsCount} stops`} />
            </Stack>
          </Box>
          <Stack alignItems={{ xs: 'flex-start', sm: 'flex-end' }}>
            <Stack direction="row" spacing={1} alignItems="baseline">
              <Typography variant="h5" sx={{ fontWeight: 800 }}>₹{priceNow}</Typography>
              {hasDiscount && (
                <Tooltip title="Base price">
                  <Typography color="text.secondary" sx={{ textDecoration: 'line-through' }}>₹{service.base_price}</Typography>
                </Tooltip>
              )}
            </Stack>
            {hasDiscount && (
              <Chip size="small" color="secondary" icon={<LocalOfferIcon />} label="Dynamic price" sx={{ mt: 0.5 }} />
            )}
          </Stack>
        </Stack>
      </Box>
      <CardContent>
        <Grid container spacing={2}>
          <Grid item xs={12} md={8}>
            <Stack spacing={1}>
              <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                <Chip label={`Base ₹${service.base_price}`} color="primary" variant="outlined" />
                <Chip label={`${totalSeats} seats`} />
                <Chip label={`ID ${service.id?.slice?.(0, 8) || ''}`} variant="outlined" />
              </Stack>
              {!!service.stops && service.stops.length > 0 && (
                <Box sx={{ mt: 0.5 }}>
                  <Typography variant="subtitle2" color="text.secondary" sx={{ mb: 0.5 }}>Route</Typography>
                  <Stack direction="row" alignItems="center" spacing={1}>
                    <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: 'primary.main' }} />
                    <Typography variant="body2" sx={{ minWidth: 110 }}>
                      {service.origin} • {formatTime(departDate)}
                    </Typography>
                    <Box sx={{ flexGrow: 1, height: 2, bgcolor: 'divider', borderRadius: 1 }} />
                    <Typography variant="caption" color="text.secondary">{stopsCount} stop{stopsCount === 1 ? '' : 's'}</Typography>
                    <Box sx={{ flexGrow: 1, height: 2, bgcolor: 'divider', borderRadius: 1 }} />
                    <Typography variant="body2" sx={{ minWidth: 110, textAlign: 'right' }}>
                      {service.destination} • {formatTime(arriveDate)}
                    </Typography>
                    <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: 'success.main' }} />
                  </Stack>
                </Box>
              )}
            </Stack>
          </Grid>
          <Grid item xs={12} md={4}>
            <Stack alignItems={{ xs: 'flex-start', md: 'flex-end' }} spacing={0.5}>
              {service.provider ? (
                <>
                  <Typography variant="subtitle2" color="text.secondary">Service Provider</Typography>
                  <Typography variant="body1" sx={{ fontWeight: 600 }}>
                    {service.provider.company_name || service.provider.legal_name || 'Provider'}
                  </Typography>
                  {service.provider.phone && (
                    <Typography variant="body2" color="text.secondary">📞 {service.provider.phone}</Typography>
                  )}
                  {service.provider.website && (
                    <Typography variant="body2" color="primary">
                      <a href={service.provider.website} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none', color: 'inherit' }}>
                        🌐 Website
                      </a>
                    </Typography>
                  )}
                </>
              ) : (
                <Typography color="text.secondary">Provider: {service.provider_id?.slice(0,6)}</Typography>
              )}
              <Typography color="text.secondary" sx={{ mt: 1 }}>Departs: {departDate.toLocaleString()}</Typography>
              <Typography color="text.secondary">Arrives: {arriveDate.toLocaleString()}</Typography>
            </Stack>
          </Grid>
        </Grid>
        {!!service.stops && service.stops.length > 0 && (
          <Stack spacing={1} sx={{ mt: 2 }}>
            <Typography variant="subtitle2" color="text.secondary">Stops & timings</Typography>
            <Stack spacing={0.5}>
              <Typography variant="body2">0. {service.origin} — depart {new Date(service.depart_at).toLocaleString()}</Typography>
              {service.stops.map((s: any) => (
                <Typography key={s.sequence} variant="body2">{s.sequence}. {s.location} {s.arrive_at ? `arrive ${new Date(s.arrive_at).toLocaleString()}` : ''} {s.depart_at ? `• depart ${new Date(s.depart_at).toLocaleString()}` : ''}</Typography>
              ))}
              <Typography variant="body2">{(service.stops?.length || 0) + 1}. {service.destination} — arrive {new Date(service.arrive_at).toLocaleString()}</Typography>
            </Stack>
          </Stack>
        )}
        <Divider sx={{ my: 2 }} />
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ xs: 'flex-start', sm: 'center' }}>
          <Typography variant="h5" sx={{ fontWeight: 800 }}>₹{priceNow}</Typography>
          {hasDiscount && (
            <Typography color="text.secondary" sx={{ textDecoration: 'line-through' }}>₹{service.base_price}</Typography>
          )}
          <Typography color="text.secondary">per seat {service.segment_price ? '(segment)' : ''}</Typography>
        </Stack>
      </CardContent>
      <CardActions sx={{ justifyContent: 'space-between', px: 2, pb: 2 }}>
        <Typography variant="body2" color="text.secondary">Trip: {service.id?.slice?.(0, 8)}</Typography>
        <Stack direction="row" spacing={1}>
          <Button component={RouterLink} to={`/trip?id=${service.id}`} variant="text">Details</Button>
          <Button component={RouterLink} to={`/trip?id=${service.id}`} variant="contained">Select seats</Button>
        </Stack>
      </CardActions>
    </Card>
  )
}

function formatTime(d: Date): string {
  try {
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return '-'
  }
}

function formatDuration(ms: number): string {
  const totalMinutes = Math.floor(ms / 60000)
  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  if (hours <= 0 && minutes <= 0) return '—'
  if (hours <= 0) return `${minutes}m`
  if (minutes === 0) return `${hours}h`
  return `${hours}h ${minutes}m`
}

