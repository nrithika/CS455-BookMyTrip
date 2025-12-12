import React, { useState, type ReactNode } from 'react'
import { Link as RouterLink, useNavigate } from 'react-router-dom'
import { AppBar, Avatar, Box, Chip, CssBaseline, Divider, Drawer, IconButton, List, ListItem, ListItemButton, ListItemIcon, ListItemText, Toolbar, Tooltip, Typography, Stack } from '@mui/material'
import type { Theme } from '@mui/material/styles'
import MenuIcon from '@mui/icons-material/Menu'
import SearchIcon from '@mui/icons-material/Search'
import PeopleIcon from '@mui/icons-material/People'
import DashboardIcon from '@mui/icons-material/Dashboard'
import AddBoxIcon from '@mui/icons-material/AddBox'
import HomeWorkIcon from '@mui/icons-material/HomeWork'
import NotificationsIcon from '@mui/icons-material/Notifications'
import ForumIcon from '@mui/icons-material/Forum'
import LogoutIcon from '@mui/icons-material/Logout'
import DarkModeIcon from '@mui/icons-material/DarkMode'
import LightModeIcon from '@mui/icons-material/LightMode'
import { useAuth } from '../lib/auth'
import { useColorMode } from '../lib/colorMode'
import { useLocation } from 'react-router-dom'

const drawerWidth = 260

export default function Shell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const { role, logout, token } = useAuth()
  const { mode, toggle } = useColorMode()
  const location = useLocation()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/', { replace: true })
  }

  const customerItems = [
    { to: '/dashboard', icon: <DashboardIcon />, text: 'My Bookings' },
    { to: '/search', icon: <SearchIcon />, text: 'Search' },
    { to: '/passengers', icon: <PeopleIcon />, text: 'Passengers' },
    { to: '/ai-chat', icon: <ForumIcon />, text: 'AI Chat' },
    { to: '/notifications', icon: <NotificationsIcon />, text: 'Notifications' },
  ]
  const providerItems = [
    { to: '/provider/home', icon: <HomeWorkIcon />, text: 'Home' },
    { to: '/provider/service', icon: <AddBoxIcon />, text: 'Add Service' },
    { to: '/provider/trips', icon: <DashboardIcon />, text: 'Trip Manager' },
    { to: '/notifications', icon: <NotificationsIcon />, text: 'Notifications' },
  ]

  const drawer = (
    <div>
      <Toolbar>
        <Stack direction="row" spacing={1} alignItems="center">
          <Avatar sx={{ width: 32, height: 32 }}>B</Avatar>
          <Typography variant="h6" noWrap>BookYourTrip</Typography>
        </Stack>
      </Toolbar>
      <Divider />
      <List sx={{ py: 1 }}>
        {(role === 'provider' ? providerItems : customerItems).map((item) => (
          <ListItem key={item.to} disablePadding>
            <ListItemButton component={RouterLink} to={item.to} onClick={()=> setMobileOpen(false)} selected={location.pathname === item.to}>
              <ListItemIcon>{item.icon}</ListItemIcon>
              <ListItemText primary={item.text} />
            </ListItemButton>
          </ListItem>
        ))}
      </List>
      <Divider />
      <List sx={{ py: 1 }}>
        <ListItem disablePadding>
          <ListItemButton onClick={toggle}>
            <ListItemIcon>{mode==='light'?<DarkModeIcon/>:<LightModeIcon/>}</ListItemIcon>
            <ListItemText primary={mode==='light'?'Dark mode':'Light mode'} />
          </ListItemButton>
        </ListItem>
        <ListItem disablePadding>
          <ListItemButton onClick={handleLogout}>
            <ListItemIcon><LogoutIcon /></ListItemIcon>
            <ListItemText primary="Logout" />
          </ListItemButton>
        </ListItem>
      </List>
    </div>
  )

  // If not authenticated OR on landing page, render content without app chrome
  if (!token || location.pathname === '/') {
    return (
      <Box sx={{ display: 'flex', minHeight: '100vh', width: '100%' }}>
        {children}
      </Box>
    )
  }

  return (
    <Box sx={{ display: 'flex' }}>
      <CssBaseline />
      <AppBar position="fixed" sx={{ zIndex: (theme: Theme) => theme.zIndex.drawer + 1, backgroundImage: (t: Theme)=> t.palette.mode==='light' ? 'linear-gradient(90deg, #1e88e5, #673ab7)' : 'linear-gradient(90deg, #1f2937, #0f172a)' }}>
        <Toolbar>
          <IconButton color="inherit" edge="start" onClick={() => setMobileOpen(true)} sx={{ mr: 2, display: { sm: 'none' } }}>
            <MenuIcon />
          </IconButton>
          <Stack direction="row" alignItems="center" spacing={1} sx={{ flexGrow: 1 }}>
            <Typography variant="h6" noWrap component="div">
              {role ? (role === 'provider' ? 'Provider' : 'Customer') : ''}
            </Typography>
            {role && (
              <Chip size="small" label={role} color="secondary" sx={{ color: 'white' }} />
            )}
          </Stack>
          {!!token && (
            <Tooltip title={role || ''}>
              <Avatar sx={{ width: 36, height: 36 }}>{(role||'U').charAt(0).toUpperCase()}</Avatar>
            </Tooltip>
          )}
        </Toolbar>
      </AppBar>
      <Box component="nav" sx={{ width: { sm: drawerWidth }, flexShrink: { sm: 0 } }} aria-label="navigation">
        <Drawer variant="temporary" open={mobileOpen} onClose={() => setMobileOpen(false)} ModalProps={{ keepMounted: true }} sx={{ display: { xs: 'block', sm: 'none' }, '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth } }}>
          {drawer}
        </Drawer>
        <Drawer variant="permanent" sx={{ display: { xs: 'none', sm: 'block' }, '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth } }} open>
          {drawer}
        </Drawer>
      </Box>
      <Box component="main" sx={{ flexGrow: 1, p: { xs: 2, sm: 3 }, width: { sm: `calc(100% - ${drawerWidth}px)` } }}>
        <Toolbar />
        {children}
      </Box>
    </Box>
  )
}


