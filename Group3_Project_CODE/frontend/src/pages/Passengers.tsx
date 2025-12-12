import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Box, Button, Card, CardContent, Grid, Stack, TextField, Typography } from '@mui/material'
import PageHeader from '../components/PageHeader'

export default function Passengers() {
  const [list, setList] = useState<any[]>([])
  const [form, setForm] = useState({ name: '', age: '', gender: '', nationality: '', id_doc: '' })

  const load = async () => setList(await api.listPassengers())
  useEffect(() => { load() }, [])

  return (
    <Box>
      <PageHeader title="Passenger Profiles" subtitle="Save frequent traveler details" />
      <Card sx={{ mb: 2, borderRadius: 3 }}>
        <CardContent>
          <form onSubmit={async (e) => { e.preventDefault(); await api.upsertPassenger({ ...form, age: form.age ? Number(form.age) : null }); setForm({ name: '', age: '', gender: '', nationality: '', id_doc: '' }); load() }}>
            <Grid container spacing={2} alignItems="center">
              <Grid item xs={12} sm={4}><TextField fullWidth label="Name" value={form.name} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, name: e.target.value })} /></Grid>
              <Grid item xs={12} sm={2}><TextField fullWidth label="Age" value={form.age} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, age: e.target.value })} /></Grid>
              <Grid item xs={12} sm={2}><TextField fullWidth label="Gender" value={form.gender} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, gender: e.target.value })} /></Grid>
              <Grid item xs={12} sm={2}><TextField fullWidth label="Nationality" value={form.nationality} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, nationality: e.target.value })} /></Grid>
              <Grid item xs={12} sm={2}><TextField fullWidth label="ID Doc" value={form.id_doc} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, id_doc: e.target.value })} /></Grid>
              <Grid item xs={12} sm={'auto'}><Button type="submit" variant="contained">Save</Button></Grid>
            </Grid>
          </form>
        </CardContent>
      </Card>

      <Grid container spacing={2}>
        {list.map((p: any) => (
          <Grid item xs={12} md={6} key={p.id}>
            <Card sx={{ borderRadius: 3 }}>
              <CardContent>
                <Typography variant="h6">{p.name} {p.age ? `(${p.age})` : ''}</Typography>
                <Typography color="text.secondary">{p.gender} {p.nationality}</Typography>
                <Typography color="text.secondary">ID: {p.id_doc || '-'}</Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>
    </Box>
  )
}

