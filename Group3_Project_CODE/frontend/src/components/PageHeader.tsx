import { Box, Stack, Typography } from '@mui/material'

export default function PageHeader({ title, subtitle, actions }: { title: string, subtitle?: string, actions?: React.ReactNode }) {
  return (
    <Box sx={{
      mb: 3,
      p: 3,
      borderRadius: 3,
      position: 'relative',
      overflow: 'hidden',
      bgcolor: (t) => t.palette.background.paper,
      border: (t) => `1px solid ${t.palette.divider}`,
      '::before': {
        content: '""',
        position: 'absolute',
        inset: 0,
        background: (t) => t.palette.mode === 'light'
          ? 'radial-gradient(1200px 280px at -10% -40%, rgba(30,136,229,0.08), transparent 60%), radial-gradient(900px 220px at 120% -20%, rgba(103,58,183,0.08), transparent 60%)'
          : 'radial-gradient(1200px 280px at -10% -40%, rgba(144,202,249,0.12), transparent 60%), radial-gradient(900px 220px at 120% -20%, rgba(99,102,241,0.12), transparent 60%)',
        pointerEvents: 'none'
      }
    }}>
      <Stack direction={{ xs: 'column', sm: 'row' }} alignItems={{ xs: 'flex-start', sm: 'center' }} spacing={2} sx={{ position: 'relative' }}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h5">{title}</Typography>
          {!!subtitle && <Typography color="text.secondary">{subtitle}</Typography>}
        </Box>
        {!!actions && <Stack direction="row" spacing={1}>{actions}</Stack>}
      </Stack>
    </Box>
  )
}


