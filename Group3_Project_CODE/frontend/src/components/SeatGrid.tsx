import React from 'react'
import { Box, Stack, Typography } from '@mui/material'

export default function SeatGrid({ rows, cols, ownedSeats = [], selected = [], onToggle }: { rows: number, cols: number, ownedSeats?: string[], selected?: string[], onToggle: (seat: string) => void }) {
  const makeSeatNo = (r: number, c: number) => `${r+1}${String.fromCharCode(65+c)}`
  return (
    <>
    <Box sx={{ display: 'grid', gridTemplateColumns: `repeat(${cols}, 40px)`, gap: 1, mb: 1 }}>
      {Array.from({ length: rows }).flatMap((_, r) => (
        Array.from({ length: cols }).map((_, c) => {
          const seat = makeSeatNo(r, c)
          const owned = ownedSeats.includes(seat)
          const isSelected = selected.includes(seat)
          return (
            <Box
              key={seat}
              role={owned ? undefined : 'button'}
              aria-label={`Seat ${seat}${owned ? ' unavailable' : isSelected ? ' selected' : ''}`}
              onClick={() => !owned && onToggle(seat)}
              sx={{
                width: 40,
                height: 40,
                borderRadius: 1.5,
                display: 'grid',
                placeItems: 'center',
                cursor: owned ? 'not-allowed' : 'pointer',
                fontSize: 12,
                fontWeight: 700,
                transition: 'transform .12s ease, box-shadow .12s ease, background-color .12s ease',
                bgcolor: (t) => owned
                  ? (t.palette.mode==='light'?'#ef9a9a':'#7f1d1d')
                  : isSelected
                    ? (t.palette.mode==='light'?'#a5d6a7':'#064e3b')
                    : (t.palette.mode==='light'?'#e0e0e0':'#374151'),
                color: (t)=> t.palette.mode==='light'?'#111':'#e5e7eb',
                border: (t)=> `1px solid ${t.palette.divider}`,
                '&:hover': owned ? {} : { transform: 'translateY(-1px)', boxShadow: 2 },
                outline: 'none',
                '&:focus-visible': { boxShadow: (t)=> `0 0 0 2px ${t.palette.primary.main}` }
              }}
            >{seat}</Box>
          )
        })
      ))}
    </Box>
    <Stack direction="row" spacing={2} alignItems="center">
      <Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 16, height: 16, bgcolor: (t)=> t.palette.mode==='light'?'#e0e0e0':'#374151', borderRadius: .5, border: (t)=> `1px solid ${t.palette.divider}` }} /> <Typography variant="caption">Available</Typography></Stack>
      <Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 16, height: 16, bgcolor: (t)=> t.palette.mode==='light'?'#a5d6a7':'#064e3b', borderRadius: .5, border: (t)=> `1px solid ${t.palette.divider}` }} /> <Typography variant="caption">Selected</Typography></Stack>
      <Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 16, height: 16, bgcolor: (t)=> t.palette.mode==='light'?'#ef9a9a':'#7f1d1d', borderRadius: .5, border: (t)=> `1px solid ${t.palette.divider}` }} /> <Typography variant="caption">Unavailable</Typography></Stack>
    </Stack>
    </>
  )
}

