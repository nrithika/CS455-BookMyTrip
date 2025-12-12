import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Box, Button, Card, CardContent, Grid, MenuItem, Select, Stack, TextField, Typography } from '@mui/material'
import type { SelectChangeEvent } from '@mui/material/Select'
import PageHeader from '../components/PageHeader'
import SeatGrid from '../components/SeatGrid'

export default function Book() {
  const [services, setServices] = useState<any[]>([])
  const [tripId, setTripId] = useState('')
  const [selectedService, setSelectedService] = useState<any | null>(null)
  const [selected, setSelected] = useState<any[]>([])
  const [passengers, setPassengers] = useState<any[]>([])
  const [paymentId, setPaymentId] = useState('')
  const [otp, setOtp] = useState('')

  useEffect(() => { api.listPassengers().then(setPassengers) }, [])

  return (
    <Box>
      <PageHeader title="Book Seats" subtitle="Select seats and complete payment" />
      <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
        <Button variant="outlined" onClick={async () => setServices(await api.searchServices('NYC', 'Boston', '2025-10-10'))}>Load Example Services</Button>
        <Select value={tripId} onChange={(e: SelectChangeEvent<string>) => {
          const id = e.target.value as string
          setTripId(id)
          setSelectedService(services.find((s: any) => s.id === id) || null)
        }} displayEmpty sx={{ minWidth: 360 }}>
          <MenuItem value=""><em>Select trip</em></MenuItem>
          {services.map((s: any) => <MenuItem key={s.id} value={s.id}>{s.mode} {s.origin}→{s.destination} {new Date(s.depart_at).toLocaleString()}</MenuItem>)}
        </Select>
      </Stack>

      <Grid container spacing={2}>
        <Grid item xs={12} md={8}>
          <Card sx={{ borderRadius: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Seat Map</Typography>
              <SeatGrid rows={10} cols={4} ownedSeats={[]} selected={selected.map((s: any) => s.seat_no)} onToggle={(seat: string) => {
                setSelected((prev: any[]) => prev.find((p: any) => p.seat_no === seat) ? prev.filter((p: any) => p.seat_no !== seat) : [...prev, { seat_no: seat, passenger_profile_id: passengers[0]?.id }])
              }} />
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={4}>
          <Card sx={{ borderRadius: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Summary</Typography>
              <Typography sx={{ mb: 1 }}>Seats: {selected.map((s: any) => s.seat_no).join(', ') || '-'}</Typography>
              <Button fullWidth variant="contained" disabled={!tripId || selected.length === 0} onClick={async () => {
                const totalNodes = ((selectedService?.stops?.length || 0) + 2)
                const payload = { trip_id: tripId, seats: selected, from_index: 0, to_index: Math.max(1, totalNodes - 1) }
                const r = await api.initiateBooking(payload as any);
                const p = await api.paymentStart(r.booking_id);
                setPaymentId(p.payment_id);
                alert('Payment OTP sent to your email');
              }}>Initiate & Start Payment</Button>
              <Stack direction="row" spacing={1} sx={{ mt: 2 }}>
                <TextField label="Payment OTP" value={otp} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setOtp(e.target.value)} />
                <Button variant="outlined" disabled={!paymentId} onClick={async () => { const r = await api.paymentVerify(paymentId, otp); alert('Booking state: ' + r.state) }}>Verify</Button>
              </Stack>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  )
}

