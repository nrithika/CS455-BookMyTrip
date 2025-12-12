import React, { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { ThemeProvider, CssBaseline } from '@mui/material'
import { createTheme } from '@mui/material/styles'

type Mode = 'light' | 'dark'

const ColorModeContext = createContext<{ mode: Mode, toggle: () => void } | undefined>(undefined)

function makeTheme(mode: Mode) {
  return createTheme({
    palette: {
      mode,
      primary: { main: mode === 'light' ? '#1e88e5' : '#90caf9' },
      secondary: { main: mode === 'light' ? '#ff6d00' : '#ffb74d' },
      success: { main: mode === 'light' ? '#2e7d32' : '#81c784' },
      warning: { main: mode === 'light' ? '#ed6c02' : '#ffb74d' },
      error: { main: mode === 'light' ? '#d32f2f' : '#ef9a9a' },
      background: {
        default: mode === 'light' ? '#f7f9fc' : '#0f1115',
        paper: mode === 'light' ? '#ffffff' : '#111826',
      },
      divider: mode === 'light' ? 'rgba(0,0,0,0.08)' : 'rgba(255,255,255,0.12)'
    },
    typography: {
      fontFamily: 'Inter, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif',
      h1: { fontWeight: 800, letterSpacing: -0.8 },
      h2: { fontWeight: 800, letterSpacing: -0.6 },
      h3: { fontWeight: 700, letterSpacing: -0.4 },
      h4: { fontWeight: 700 },
      h5: { fontWeight: 700 },
      h6: { fontWeight: 700 },
      button: { textTransform: 'none', fontWeight: 600 },
      subtitle1: { opacity: 0.9 },
      subtitle2: { opacity: 0.9 },
    },
    shape: { borderRadius: 14 },
    shadows: [
      'none',
      '0 2px 8px rgba(0,0,0,0.06)',
      '0 4px 12px rgba(0,0,0,0.08)',
      '0 6px 20px rgba(0,0,0,0.10)',
      '0 8px 24px rgba(0,0,0,0.12)',
      '0 10px 28px rgba(0,0,0,0.14)',
      ...Array(19).fill('0 8px 24px rgba(0,0,0,0.12)')
    ] as any,
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          body: {
            backgroundImage: mode === 'light'
              ? 'radial-gradient(600px 300px at 10% 10%, rgba(30,136,229,0.06), transparent 60%), radial-gradient(600px 300px at 90% 30%, rgba(255,109,0,0.06), transparent 60%)'
              : 'radial-gradient(600px 300px at 10% 10%, rgba(144,202,249,0.15), transparent 60%), radial-gradient(600px 300px at 90% 30%, rgba(255,183,77,0.12), transparent 60%)',
          },
        },
      },
      MuiPaper: {
        styleOverrides: {
          root: {
            backgroundImage: 'none',
          }
        }
      },
      MuiCard: {
        styleOverrides: {
          root: {
            borderRadius: 18,
            border: mode === 'light' ? '1px solid #eaeef4' : '1px solid rgba(255,255,255,0.08)',
            transition: 'box-shadow .2s, transform .2s',
          }
        }
      },
      MuiAppBar: {
        styleOverrides: {
          root: {
            boxShadow: 'none',
            backdropFilter: 'saturate(140%) blur(6px)',
            borderBottom: mode === 'light' ? '1px solid #e5e7eb' : '1px solid #1f2937',
          }
        }
      },
      MuiDrawer: {
        styleOverrides: {
          paper: {
            backgroundImage: 'none',
            backdropFilter: 'saturate(120%) blur(4px)'
          }
        }
      },
      MuiButton: {
        styleOverrides: {
          root: {
            borderRadius: 999,
            paddingLeft: 16,
            paddingRight: 16,
            transition: 'transform .12s ease, box-shadow .12s ease',
            '&:active': { transform: 'translateY(1px)' }
          }
        }
      },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 12,
          }
        }
      },
      MuiListItemButton: {
        styleOverrides: {
          root: {
            borderRadius: 10,
            marginInline: 8,
            transition: 'background-color .12s ease, color .12s ease',
            '&.Mui-selected': {
              background:
                mode === 'light'
                  ? 'linear-gradient(90deg, rgba(30,136,229,0.08), rgba(103,58,183,0.06))'
                  : 'linear-gradient(90deg, rgba(144,202,249,0.12), rgba(99,102,241,0.10))',
              fontWeight: 600,
            },
            '&.Mui-selected:hover': {
              background:
                mode === 'light'
                  ? 'linear-gradient(90deg, rgba(30,136,229,0.12), rgba(103,58,183,0.10))'
                  : 'linear-gradient(90deg, rgba(144,202,249,0.16), rgba(99,102,241,0.14))',
            }
          }
        }
      },
      MuiChip: {
        styleOverrides: {
          root: {
            borderRadius: 999
          }
        }
      },
      MuiContainer: { defaultProps: { maxWidth: 'lg' } },
    },
  })
}

export function ColorModeProvider({ children }: { children: React.ReactNode }) {
  const [mode, setMode] = useState<Mode>(() => (localStorage.getItem('color-mode') as Mode) || 'light')
  useEffect(() => { localStorage.setItem('color-mode', mode) }, [mode])
  const toggle = () => setMode(m => (m === 'light' ? 'dark' : 'light'))
  const theme = useMemo(() => makeTheme(mode), [mode])
  const value = useMemo(() => ({ mode, toggle }), [mode])
  return (
    <ColorModeContext.Provider value={value}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        {children}
      </ThemeProvider>
    </ColorModeContext.Provider>
  )
}

export function useColorMode() {
  const ctx = useContext(ColorModeContext)
  if (!ctx) throw new Error('useColorMode must be used within ColorModeProvider')
  return ctx
}


