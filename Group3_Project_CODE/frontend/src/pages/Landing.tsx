import { useEffect, useMemo, useState, FormEvent, ChangeEvent } from 'react'
import { Box, Button, Card, CardContent, Stack, TextField, ToggleButton, ToggleButtonGroup, Typography, Alert, Stepper, Step, StepLabel } from '@mui/material'
import { useNavigate, useLocation, Link as RouterLink } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { api } from '../lib/api'

const images = [
  '/handingpage/1.jpg',
  '/handingpage/2.jpg',
  '/handingpage/3.jpg',
  '/handingpage/4.jpg',
]

export default function Landing() {
  const navigate = useNavigate()
  const location = useLocation()
  const { token, role, setRole, loginCustomer, loginProvider } = useAuth()
  const [active, setActive] = useState(0)
  const [email, setEmail] = useState('')
  const [regToken, setRegToken] = useState('')
  const [otp, setOtp] = useState('')
  const [password, setPassword] = useState('')
  const [mode, setMode] = useState<'customer' | 'provider'>('customer')
  const [step, setStep] = useState<'login' | 'start' | 'verify' | 'setpass'>('login')
  const [msg, setMsg] = useState('')
  const [msgType, setMsgType] = useState<'success' | 'info' | 'error'>('info')

  const nextUrl = useMemo(() => new URLSearchParams(location.search).get('next') || '', [location.search])

  useEffect(() => {
    if (token && role) {
      if (nextUrl && ((role === 'customer' && nextUrl.startsWith('/')) || (role === 'provider' && nextUrl.startsWith('/provider')))) {
        navigate(nextUrl, { replace: true })
      } else {
        navigate(role === 'provider' ? '/provider/home' : '/search', { replace: true })
      }
    }
  }, [token, role, navigate, nextUrl])

  useEffect(() => {
    const id = setInterval(() => setActive((i) => (i + 1) % images.length), 5000)
    return () => clearInterval(id)
  }, [])

  const currentImage = useMemo(() => images[active], [active])

  return (
    <Box sx={{ position: 'relative', minHeight: { xs: '100dvh', md: '100vh' }, width: '100vw', overflow: 'hidden' }}>
      <Box sx={{ position: 'absolute', inset: 0, backgroundImage: `url(${currentImage})`, backgroundSize: 'cover', backgroundPosition: 'center', backgroundRepeat: 'no-repeat', filter: 'brightness(0.8)' }} />
      <Box sx={{ position: 'absolute', inset: 0, background: 'linear-gradient(90deg, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.35) 40%, rgba(0,0,0,0.2) 100%)' }} />
      <Box sx={{ position: 'relative', zIndex: 1, display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', px: { xs: 2, md: 6 }, py: 3 }}>
          <Typography variant="h6" sx={{ color: '#fff', fontWeight: 800 }}>BookYourTrip</Typography>
          <Stack direction="row" spacing={2}>
            <Button variant="text" sx={{ color: '#fff' }} onClick={() => setStep('login')}>Sign In</Button>
            <Button variant="outlined" sx={{ color: '#fff', borderColor: 'rgba(255,255,255,0.6)' }} onClick={() => setStep('start')}>Sign Up</Button>
          </Stack>
        </Box>

        <Box sx={{ flex: 1, display: 'grid', gridTemplateColumns: { md: '1.2fr 0.8fr', xs: '1fr' }, alignItems: 'center', gap: 4, px: { xs: 2, md: 6 }, pb: 8 }}>
          <Box>
            <Typography variant="h2" sx={{ color: '#fff', fontWeight: 800, lineHeight: 1.1, mb: 2, fontSize: { xs: 42, md: 72 } }}>
              Book Your Trip
            </Typography>
            <Typography variant="h6" sx={{ color: 'rgba(255,255,255,0.9)', fontWeight: 500, maxWidth: 720, mb: 3 }}>
              Easily search and book tickets for buses, trains, flights, and ferries.
            </Typography>
            <Button size="large" variant="contained" sx={{ px: 4 }} onClick={() => setStep('start')}>Get Started</Button>
          </Box>

          <Box sx={{ justifySelf: 'end' }}>
            <Card id="auth-card" elevation={10} sx={{ width: { xs: 'min(100vw - 32px, 720px)', sm: 720 }, height: 600, background: 'linear-gradient(135deg, rgba(255,255,255,0.22), rgba(255,255,255,0.10))', border: '1px solid rgba(255,255,255,0.24)', boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.36), 0 28px 80px rgba(0,0,0,0.38)', backdropFilter: 'saturate(180%) blur(18px)', WebkitBackdropFilter: 'saturate(180%) blur(18px)', borderRadius: 4 }}>
              <CardContent sx={{ height: '100%', display: 'flex', flexDirection: 'column', color: '#0b0f1a' }}>
                <Typography variant="h6" gutterBottom>{step === 'login' ? 'Welcome back' : 'Create your account'}</Typography>
                <ToggleButtonGroup exclusive value={mode} onChange={(_e: unknown, v: 'customer' | 'provider' | null) => v && setMode(v)} sx={{ mb: 2, background: 'rgba(255,255,255,0.16)', borderRadius: 4, p: 0.5, '& .MuiToggleButton-root': { border: 0, borderRadius: 4 }, '& .Mui-selected': { bgcolor: 'rgba(255,255,255,0.64)!important', color: '#0b0f1a', boxShadow: '0 6px 16px rgba(0,0,0,0.16)' } }}>
                  <ToggleButton value="customer">Customer</ToggleButton>
                  <ToggleButton value="provider">Service Provider</ToggleButton>
                </ToggleButtonGroup>
                <Stack direction="row" spacing={1} sx={{ mb: 2 }}>
                  <Button size="large" variant={step==='login'?'contained':'outlined'} sx={{ borderRadius: 4, px: 2.5, fontWeight: 700, ...(step==='login'?{ bgcolor: '#062a6e', '&:hover': { bgcolor: '#041c4b' } }:{ color: '#062a6e', borderColor: '#062a6e', '&:hover': { bgcolor: 'rgba(6,42,110,0.08)', borderColor: '#041c4b', color: '#041c4b' } }) }} onClick={() => setStep('login')}>Login</Button>
                  <Button size="large" variant={step!=='login'?'contained':'outlined'} sx={{ borderRadius: 4, px: 2.5, fontWeight: 700, ...(step!=='login'?{ bgcolor: '#062a6e', '&:hover': { bgcolor: '#041c4b' } }:{ color: '#062a6e', borderColor: '#062a6e', '&:hover': { bgcolor: 'rgba(6,42,110,0.08)', borderColor: '#041c4b', color: '#041c4b' } }) }} onClick={() => setStep('start')}>Register</Button>
                </Stack>
                {msg && <Alert severity={msgType} sx={{ mb: 2 }}>{msg}</Alert>}

                {step === 'login' && (
                  <Stack component="form" spacing={2} sx={{ flex: 1 }} onSubmit={async (e: FormEvent<HTMLFormElement>) => {
                    e.preventDefault()
                    try {
                      if (mode === 'customer') { await loginCustomer(email.trim().toLowerCase(), password); setRole('customer') }
                      else { await loginProvider(email.trim().toLowerCase(), password); setRole('provider') }
                      setMsgType('success'); setMsg('Logged in successfully')
                      const target = (() => {
                        if (mode === 'customer' && nextUrl && nextUrl.startsWith('/')) return nextUrl
                        if (mode === 'provider' && nextUrl && nextUrl.startsWith('/provider')) return nextUrl
                        return mode === 'provider' ? '/provider/home' : '/search'
                      })()
                      navigate(target, { replace: true })
                    } catch (err: any) {
                      setMsgType('error'); setMsg(err?.message || 'Login failed')
                    }
                  }}>
                    <TextField variant="filled" InputProps={{ disableUnderline: true }} sx={{ bgcolor: 'rgba(255,255,255,0.78)', borderRadius: 4 }} label="Email" value={email} onChange={(e: ChangeEvent<HTMLInputElement>) => setEmail(e.target.value)} fullWidth required />
                    <TextField variant="filled" InputProps={{ disableUnderline: true }} sx={{ bgcolor: 'rgba(255,255,255,0.78)', borderRadius: 4 }} label="Password" type="password" value={password} onChange={(e: ChangeEvent<HTMLInputElement>) => setPassword(e.target.value)} fullWidth required />
                    <Button type="submit" variant="contained" sx={{ bgcolor: '#0d47a1', '&:hover': { bgcolor: '#08306b' } }}>Sign In</Button>
                  </Stack>
                )}

                {step !== 'login' && (
                  <>
                    <Stepper activeStep={step==='start'?0:step==='verify'?1:2} sx={{ mb: 2 }}>
                      <Step><StepLabel>Start</StepLabel></Step>
                      <Step><StepLabel>Verify</StepLabel></Step>
                      <Step><StepLabel>Set Password</StepLabel></Step>
                    </Stepper>

                    {step === 'start' && (
                      <Stack spacing={2} sx={{ flex: 1 }}>
                        <TextField variant="filled" InputProps={{ disableUnderline: true }} sx={{ bgcolor: 'rgba(255,255,255,0.78)', borderRadius: 4 }} label="Email" value={email} onChange={(e: ChangeEvent<HTMLInputElement>) => setEmail(e.target.value)} fullWidth required />
                        <Button variant="contained" sx={{ bgcolor: '#0d47a1', '&:hover': { bgcolor: '#08306b' } }} onClick={async () => {
                          try {
                            if (mode === 'customer') await api.customerRegisterStart(email.trim().toLowerCase())
                            else await api.providerRegisterStart(email.trim().toLowerCase())
                            setMsgType('info'); setMsg('OTP sent to email')
                            setStep('verify')
                          } catch (e: any) {
                            setMsgType('error'); setMsg(e.message || 'Failed to send OTP')
                          }
                        }}>Send OTP</Button>
                      </Stack>
                    )}

                    {step === 'verify' && (
                      <Stack spacing={2} sx={{ flex: 1 }}>
                        <TextField variant="filled" InputProps={{ disableUnderline: true }} sx={{ bgcolor: 'rgba(255,255,255,0.78)', borderRadius: 4 }} label="OTP" value={otp} onChange={(e: ChangeEvent<HTMLInputElement>) => setOtp(e.target.value)} required />
                        <Button variant="contained" sx={{ bgcolor: '#0d47a1', '&:hover': { bgcolor: '#08306b' } }} onClick={async () => {
                          try {
                            if (mode === 'customer') {
                              const r = await api.customerRegisterVerify(email.trim().toLowerCase(), otp.trim())
                              setRegToken(r.registration_token)
                            } else {
                              const r = await api.providerRegisterVerify(email.trim().toLowerCase(), otp.trim())
                              setRegToken(r.registration_token)
                            }
                            setMsgType('success'); setMsg('OTP verified'); setStep('setpass')
                          } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Verification failed') }
                        }}>Verify OTP</Button>
                      </Stack>
                    )}

                    {step === 'setpass' && (
                      <Stack spacing={2} sx={{ flex: 1 }}>
                        <TextField variant="filled" InputProps={{ disableUnderline: true }} sx={{ bgcolor: 'rgba(255,255,255,0.78)', borderRadius: 4 }} label="Password" type="password" value={password} onChange={(e: ChangeEvent<HTMLInputElement>) => setPassword(e.target.value)} required />
                        <Button variant="contained" sx={{ bgcolor: '#0d47a1', '&:hover': { bgcolor: '#08306b' } }} onClick={async () => {
                          try {
                            if (mode === 'customer') await api.customerRegisterSetPassword(email.trim().toLowerCase(), regToken.trim(), password)
                            else await api.providerRegisterSetPassword(email.trim().toLowerCase(), regToken.trim(), password)
                            setMsgType('success'); setMsg('Registered, please login'); setStep('login')
                          } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Failed to set password') }
                        }}>Set Password</Button>
                      </Stack>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
          </Box>
        </Box>
      </Box>
    </Box>
  )
}


