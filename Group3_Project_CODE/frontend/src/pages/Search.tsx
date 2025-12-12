import React, { useEffect, useMemo, useState } from 'react'
import { api } from '../lib/api'
import {
  Box,
  Button,
  Grid,
  TextField,
  Typography,
  ToggleButton,
  ToggleButtonGroup,
  Drawer,
  Stack,
  Skeleton,
  Alert,
  Chip,
  Card,
  CardContent,
  Divider,
  Paper,
  InputAdornment,
  IconButton,
  Select,
  MenuItem,
  Slider,
  Autocomplete,
} from '@mui/material'
import SwapHorizIcon from '@mui/icons-material/SwapHoriz'
import SearchIcon from '@mui/icons-material/Search'
import FilterAltIcon from '@mui/icons-material/FilterAlt'
import SortIcon from '@mui/icons-material/Sort'
import PlaceIcon from '@mui/icons-material/Place'
import EventIcon from '@mui/icons-material/Event'
import PageHeader from '../components/PageHeader'
import ServiceCard from '../components/ServiceCard'

const popularLocations: string[] = [
  'New York', 'Boston', 'San Francisco', 'Los Angeles', 'Chicago', 'Seattle', 'Austin', 'Miami', 'Washington DC', 'Philadelphia',
]

type SortBy = 'relevance' | 'price_asc' | 'price_desc' | 'depart_asc' | 'depart_desc' | 'duration_asc'

function readRecentSearches(): { source: string; destination: string; date: string }[] {
  try {
    const raw = localStorage.getItem('recent_searches')
    if (!raw) return []
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed.slice(0, 8)
  } catch {
    return []
  }
}

function writeRecentSearches(item: { source: string; destination: string; date: string }) {
  try {
    const current = readRecentSearches()
    const withoutDup = current.filter(
      (r) => !(r.source === item.source && r.destination === item.destination && r.date === item.date)
    )
    const next = [item, ...withoutDup].slice(0, 8)
    localStorage.setItem('recent_searches', JSON.stringify(next))
  } catch {
    // ignore
  }
}

export default function Search() {
  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [date, setDate] = useState('')
  const [results, setResults] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [mode, setMode] = useState<string | null>(null)
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [priceMin, setPriceMin] = useState<string>('')
  const [priceMax, setPriceMax] = useState<string>('')
  const [seatsMin, setSeatsMin] = useState<string>('')
  const [error, setError] = useState<string>('')
  const [optimize, setOptimize] = useState<'balanced' | 'cost' | 'time' | 'popularity'>('balanced')
  const [recs, setRecs] = useState<{ items: { trip_id: string; mode: string; origin: string; destination: string; depart_at: string; arrive_at?: string; score: number; rationale?: string | null }[] } | null>(null)
  const [sortBy, setSortBy] = useState<SortBy>('relevance')
  const recentSearches = useMemo(() => readRecentSearches(), [])

  const handleSearch = async () => {
    if (!source.trim() || !destination.trim() || !date.trim()) {
      setError('Please select source, destination, and date')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await api.searchServices(source.trim(), destination.trim(), date.trim())
      setResults(res)
      writeRecentSearches({ source: source.trim(), destination: destination.trim(), date: date.trim() })
      try {
        const r = await api.aiSearchRecommendations(source.trim(), destination.trim(), date.trim(), optimize)
        setRecs(r)
      } catch { setRecs({ items: [] } as any) }
    } catch (err: any) {
      setResults([])
      setError(err?.message || 'Search failed')
    } finally {
      setLoading(false)
    }
  }

  const swapEndpoints = () => {
    setSource((prev: string) => {
      const next = destination
      setDestination(prev)
      return next
    })
  }

  useEffect(() => {
    // Load some upcoming services to help users discover values
    (async () => {
      try {
        setLoading(true)
        const initial = await api.browseServices(12)
        setResults(initial)
      } catch {
        // ignore initial load errors
      } finally {
        setLoading(false)
      }
    })()
  }, [])

  const priceBounds = useMemo(() => {
    const prices = results.map((r: any) => r.segment_price ?? (r.dynamic_price ?? r.base_price)).filter((p: any) => typeof p === 'number')
    if (prices.length === 0) return { min: 0, max: 1000 }
    return { min: Math.min(...prices), max: Math.max(...prices) }
  }, [results])

  const filteredAndSorted = useMemo(() => {
    const filtered = results
      .filter((r: any) => !mode || r.mode === mode)
      .filter((r: any) => priceMin ? (r.dynamic_price ?? r.base_price) >= Number(priceMin) : true)
      .filter((r: any) => priceMax ? (r.dynamic_price ?? r.base_price) <= Number(priceMax) : true)
      .filter((r: any) => seatsMin ? (r.seat_rows * r.seat_cols) >= Number(seatsMin) : true)

    const sorted = [...filtered]
    const getPrice = (r: any) => r.segment_price ?? (r.dynamic_price ?? r.base_price)
    const getDepart = (r: any) => new Date(r.depart_at).getTime()
    const getDuration = (r: any) => new Date(r.arrive_at).getTime() - new Date(r.depart_at).getTime()
    switch (sortBy) {
      case 'price_asc':
        sorted.sort((a, b) => getPrice(a) - getPrice(b)); break
      case 'price_desc':
        sorted.sort((a, b) => getPrice(b) - getPrice(a)); break
      case 'depart_asc':
        sorted.sort((a, b) => getDepart(a) - getDepart(b)); break
      case 'depart_desc':
        sorted.sort((a, b) => getDepart(b) - getDepart(a)); break
      case 'duration_asc':
        sorted.sort((a, b) => getDuration(a) - getDuration(b)); break
      default:
        break
    }
    return sorted
  }, [results, mode, priceMin, priceMax, seatsMin, sortBy])

  return (
    <Box>
      <PageHeader
        title="Search Services"
        subtitle="Find buses, trains, flights and ferries"
        actions={
          <Stack direction="row" spacing={1}>
            <Button startIcon={<FilterAltIcon />} variant="outlined" onClick={()=> setFiltersOpen(true)}>Filters</Button>
            <Button startIcon={<SearchIcon />} variant="contained" onClick={handleSearch} disabled={loading || !source || !destination || !date}>Search</Button>
          </Stack>
        }
      />
      {!!error && (
        <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>
      )}
      <Paper elevation={0} sx={{ p: { xs: 2, md: 3 }, mb: 2, borderRadius: 3, background: (t: any)=> t.palette.mode==='light' ? 'linear-gradient(180deg, #e3f2fd, #fff)' : 'linear-gradient(180deg, #111827, #0b1220)', border: '1px solid', borderColor: 'divider' }}>
        <Grid container spacing={2} alignItems="center">
          <Grid item xs={12} md={5}>
            <Autocomplete
              freeSolo
              options={popularLocations}
              value={source}
              onInputChange={(_e: React.SyntheticEvent, v: string)=> setSource(v)}
              renderInput={(params: any) => (
                <TextField {...params} label="Source" placeholder="Where from?" fullWidth InputProps={{ ...params.InputProps, startAdornment: (
                  <InputAdornment position="start">
                    <PlaceIcon fontSize="small" />
                  </InputAdornment>
                ) }} />
              )}
            />
          </Grid>
          <Grid item xs={12} md={1} sx={{ display: 'flex', justifyContent: 'center' }}>
            <IconButton aria-label="swap" onClick={swapEndpoints} sx={{ bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider' }}>
              <SwapHorizIcon />
            </IconButton>
          </Grid>
          <Grid item xs={12} md={5}>
            <Autocomplete
              freeSolo
              options={popularLocations}
              value={destination}
              onInputChange={(_e: React.SyntheticEvent, v: string)=> setDestination(v)}
              renderInput={(params: any) => (
                <TextField {...params} label="Destination" placeholder="Where to?" fullWidth InputProps={{ ...params.InputProps, startAdornment: (
                  <InputAdornment position="start">
                    <PlaceIcon fontSize="small" />
                  </InputAdornment>
                ) }} />
              )}
            />
          </Grid>
          <Grid item xs={12} md={3}>
            <TextField type="date" label="Travel Date" helperText="e.g. 2025-10-12" InputLabelProps={{ shrink: true }} fullWidth value={date} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setDate(e.target.value)} InputProps={{ startAdornment: (
              <InputAdornment position="start">
                <EventIcon fontSize="small" />
              </InputAdornment>
            ) }} />
          </Grid>
          <Grid item xs={12} md={6}>
            <ToggleButtonGroup exclusive value={optimize} onChange={(_e: React.MouseEvent<HTMLElement>, v: 'balanced' | 'cost' | 'time' | 'popularity' | null) => v && setOptimize(v)}>
              <ToggleButton value={'balanced'}>Balanced</ToggleButton>
              <ToggleButton value={'cost'}>Cheaper</ToggleButton>
              <ToggleButton value={'time'}>Faster</ToggleButton>
              <ToggleButton value={'popularity'}>Popular</ToggleButton>
            </ToggleButtonGroup>
          </Grid>
          <Grid item xs={12} md={3}>
            <Button startIcon={<FilterAltIcon />} fullWidth variant="outlined" onClick={()=> setFiltersOpen(true)}>Filters</Button>
          </Grid>
          <Grid item xs={12} md={3}>
            <Button startIcon={<SearchIcon />} fullWidth variant="contained" onClick={handleSearch} disabled={loading || !source || !destination || !date}>Search</Button>
          </Grid>
        </Grid>

        {recentSearches.length > 0 && (
          <Stack direction="row" spacing={1} sx={{ mt: 2, flexWrap: 'wrap' }}>
            <Typography variant="body2" color="text.secondary" sx={{ mr: 1 }}>Recent:</Typography>
            {recentSearches.map((r: { source: string; destination: string; date: string }, idx: number) => (
              <Chip key={idx} onClick={()=> { setSource(r.source); setDestination(r.destination); setDate(r.date) }} label={`${r.source} → ${r.destination} • ${r.date}`} size="small" />
            ))}
          </Stack>
        )}
      </Paper>

      <Grid container spacing={2} alignItems="center" sx={{ mb: 2 }}>
        <Grid item xs={12} md={6}>
          <Stack direction="row" spacing={1} alignItems="center">
            <Typography variant="subtitle2" color="text.secondary">Showing</Typography>
            <Chip color="primary" variant="outlined" size="small" label={`${filteredAndSorted.length} services`} />
            {!!mode && <Chip size="small" label={mode} onDelete={()=> setMode(null)} />}
            {priceMin && <Chip size="small" label={`Min ₹${priceMin}`} onDelete={()=> setPriceMin('')} />}
            {priceMax && <Chip size="small" label={`Max ₹${priceMax}`} onDelete={()=> setPriceMax('')} />}
            {seatsMin && <Chip size="small" label={`≥ ${seatsMin} seats`} onDelete={()=> setSeatsMin('')} />}
          </Stack>
        </Grid>
        <Grid item xs={12} md={6}>
          <Stack direction="row" spacing={1} alignItems="center" justifyContent={{ xs: 'flex-start', md: 'flex-end' }}>
            <SortIcon fontSize="small" />
            <Select size="small" value={sortBy} onChange={(e: any)=> setSortBy(e.target.value as SortBy)}>
              <MenuItem value={'relevance'}>Relevance</MenuItem>
              <MenuItem value={'price_asc'}>Price: Low to High</MenuItem>
              <MenuItem value={'price_desc'}>Price: High to Low</MenuItem>
              <MenuItem value={'depart_asc'}>Departure: Early first</MenuItem>
              <MenuItem value={'depart_desc'}>Departure: Late first</MenuItem>
              <MenuItem value={'duration_asc'}>Duration: Shortest</MenuItem>
            </Select>
          </Stack>
        </Grid>
        <Grid item xs={12}>
          <ToggleButtonGroup exclusive value={mode} onChange={(_e: React.MouseEvent<HTMLElement>, v: string | null) => setMode(v)}>
            <ToggleButton value={null}>All</ToggleButton>
            <ToggleButton value={'bus'}>Bus</ToggleButton>
            <ToggleButton value={'train'}>Train</ToggleButton>
            <ToggleButton value={'flight'}>Flight</ToggleButton>
            <ToggleButton value={'ferry'}>Ferry</ToggleButton>
          </ToggleButtonGroup>
        </Grid>
      </Grid>
      {/* AI Recommendations for this search */}
      {recs && (
        <Box sx={{ mb: 2 }}>
          <Typography variant="h6" sx={{ mb: 1 }}>AI suggestions</Typography>
          <Grid container spacing={2}>
            {(recs.items || []).length === 0 && (
              <Grid item xs={12}>
                <Card variant="outlined" sx={{ borderRadius: 3, bgcolor: 'background.paper' }}>
                  <CardContent>
                    <Typography color="text.secondary">No personalized suggestions for this query yet.</Typography>
                  </CardContent>
                </Card>
              </Grid>
            )}
            {(recs.items || []).map((r: { trip_id: string; mode: string; origin: string; destination: string; depart_at: string; arrive_at?: string; score: number; rationale?: string | null }) => (
              <Grid item xs={12} md={6} key={r.trip_id}>
                <Card sx={{ borderRadius: 3, backgroundImage: (t: any)=> t.palette.mode==='light' ? 'linear-gradient(135deg, #fff, #f1f5f9)' : 'linear-gradient(135deg, #0b1220, #111827)' }}>
                  <CardContent>
                    <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} alignItems={{ xs: 'flex-start', md: 'center' }}>
                      <Stack direction="row" spacing={1} alignItems="center">
                        <Chip size="small" label={r.mode} />
                        <Typography fontWeight={700}>{r.origin} → {r.destination}</Typography>
                      </Stack>
                      <Typography color="text.secondary">{formatDate(r.depart_at)}</Typography>
                      <Chip size="small" sx={{ ml: { md: 'auto' } }} label={`Score ${r.score.toFixed(2)}`} />
                    </Stack>
                    {r.rationale ? (
                      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{r.rationale}</Typography>
                    ) : null}
                  </CardContent>
                </Card>
              </Grid>
            ))}
          </Grid>
          <Divider sx={{ my: 2 }} />
        </Box>
      )}
      <Grid container spacing={2}>
        {loading && Array.from({ length: 4 }).map((_, idx) => (
          <Grid item xs={12} md={6} key={idx}>
            <Box sx={{ p: 2, borderRadius: 3, bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider' }}>
              <Skeleton variant="rounded" height={28} sx={{ mb: 1, width: '60%' }} />
              <Skeleton variant="rounded" height={18} sx={{ mb: 2, width: '40%' }} />
              <Skeleton variant="rounded" height={100} />
            </Box>
          </Grid>
        ))}
        {!loading && filteredAndSorted.map((r: any) => (
          <Grid key={r.id} item xs={12} md={6}><ServiceCard service={r} /></Grid>
        ))}
        {!loading && results.length === 0 && (
          <Grid item xs={12}>
            <Box sx={{ p: 6, textAlign: 'center', bgcolor: 'background.paper', borderRadius: 3, border: '1px dashed', borderColor: 'divider' }}>
              <Typography variant="h6" gutterBottom>No results</Typography>
              <Typography color="text.secondary">Try widening the date or switching transport mode.</Typography>
            </Box>
          </Grid>
        )}
      </Grid>

      <Drawer anchor="right" open={filtersOpen} onClose={()=> setFiltersOpen(false)}>
        <Box sx={{ width: 320, p: 2 }} role="presentation">
          <Typography variant="h6" gutterBottom>Filters</Typography>
          <Stack spacing={2}>
            <Typography variant="body2" color="text.secondary">Price range</Typography>
            <Slider
              value={[Number(priceMin || priceBounds.min), Number(priceMax || priceBounds.max)]}
              onChange={(_e: Event, v: number | number[])=> {
                const [min, max] = v as number[]
                setPriceMin(String(min))
                setPriceMax(String(max))
              }}
              min={priceBounds.min}
              max={priceBounds.max}
              valueLabelDisplay="auto"
            />
            <Grid container spacing={1}>
              <Grid item xs={6}><TextField label="Min price" value={priceMin} onChange={(e: React.ChangeEvent<HTMLInputElement>)=> setPriceMin(e.target.value)} /></Grid>
              <Grid item xs={6}><TextField label="Max price" value={priceMax} onChange={(e: React.ChangeEvent<HTMLInputElement>)=> setPriceMax(e.target.value)} /></Grid>
            </Grid>
            <TextField label="Min seats" value={seatsMin} onChange={(e: React.ChangeEvent<HTMLInputElement>)=> setSeatsMin(e.target.value)} />
            <Button variant="contained" onClick={()=> setFiltersOpen(false)}>Apply</Button>
            <Button variant="text" onClick={()=> { setPriceMin(''); setPriceMax(''); setSeatsMin('') }}>Reset</Button>
          </Stack>
        </Box>
      </Drawer>
    </Box>
  )
}

function formatDate(value?: string | null) {
  if (!value) return '-'
  try {
    const d = new Date(value)
    return `${d.toLocaleDateString()} ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
  } catch {
    return value as string
  }
}

