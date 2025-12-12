import { useEffect, useState } from 'react'
import { Box, Card, CardContent, Chip, Stack, Typography } from '@mui/material'
import { useAuth } from '../lib/auth'
import { getToken } from '../lib/api'

export default function Notifications() {
  const { role } = useAuth()
  const [items, setItems] = useState<any[]>([])
  useEffect(() => { load() }, [role])
  const load = async () => {
    const base = (import.meta as any).env.VITE_API_BASE || 'http://localhost:8080'
    const url = role === 'provider' ? '/api/v1/notifications/provider' : '/api/v1/notifications/customer'
    const res = await fetch(base + url, { headers: { 'Authorization': 'Bearer ' + getToken() } })
    if (res.ok) setItems(await res.json())
  }
  return (
    <Box>
      <Typography variant="h5" gutterBottom>Notifications</Typography>
      <Stack spacing={2}>
        {items.map(n => (
          <Card key={n.id}>
            <CardContent>
              <Stack direction="row" spacing={1} alignItems="center">
                <Chip size="small" label={n.type} />
                <Typography fontWeight={600}>{n.title}</Typography>
                <Typography color="text.secondary">{n.channel}</Typography>
                <Typography color="text.secondary" sx={{ ml: 'auto' }}>{n.sent_at ? new Date(n.sent_at).toLocaleString() : ''}</Typography>
              </Stack>
              <Typography color="text.secondary" sx={{ mt: 1 }}>{n.body}</Typography>
            </CardContent>
          </Card>
        ))}
      </Stack>
    </Box>
  )
}

