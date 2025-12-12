import { useEffect, useState, FormEvent, ChangeEvent, useMemo } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Box, Button, Card, CardContent, TextField, Typography, ToggleButton, ToggleButtonGroup, Stack, Alert, Stepper, Step, StepLabel } from '@mui/material'

export default function Auth() {
  const navigate = useNavigate()
  const location = useLocation()
  const { loginCustomer, loginProvider, setRole, role: currentRole, token } = useAuth()
  const [email, setEmail] = useState('')
  const [regToken, setRegToken] = useState('')
  const [otp, setOtp] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRoleLocal] = useState<'customer' | 'provider'>('customer')
  const [step, setStep] = useState<'login' | 'start' | 'verify' | 'setpass'>('login')
  const [msg, setMsg] = useState<string>('')
  const [msgType, setMsgType] = useState<'success' | 'info' | 'error'>('info')

  const nextUrl = useMemo(() => new URLSearchParams(location.search).get('next') || '', [location.search])

  useEffect(() => {
    if (token && currentRole) {
      if (nextUrl && ((currentRole === 'customer' && nextUrl.startsWith('/')) || (currentRole === 'provider' && nextUrl.startsWith('/provider')))) {
        navigate(nextUrl, { replace: true })
      } else {
        navigate(currentRole === 'provider' ? '/provider/home' : '/dashboard', { replace: true })
      }
    }
  }, [token, currentRole, navigate, nextUrl])

  return (
    <Box sx={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', px: 2, background: 'linear-gradient(135deg, rgba(30,136,229,0.07), rgba(255,109,0,0.07))' }}>
      <Card elevation={6} sx={{ width: '100%', maxWidth: 520 }}>
        <CardContent>
          <Typography variant="h5" gutterBottom>Welcome to BookYourTrip</Typography>
          <ToggleButtonGroup exclusive value={role} onChange={(_event: unknown, v: 'customer' | 'provider' | null) => v && setRoleLocal(v)} sx={{ mb: 2 }}>
            <ToggleButton value="customer">Customer</ToggleButton>
            <ToggleButton value="provider">Service Provider</ToggleButton>
          </ToggleButtonGroup>
          <Stack direction="row" spacing={1} sx={{ mb: 2 }}>
            <Button variant={step==='login'?'contained':'outlined'} onClick={() => setStep('login')}>Login</Button>
            {role==='customer' && <Button variant={step==='start'?'contained':'outlined'} onClick={() => setStep('start')}>Register</Button>}
          </Stack>
          {msg && <Alert severity={msgType} sx={{ mb: 2 }}>{msg}</Alert>}

          {step === 'login' && (
            <Stack component="form" spacing={2} onSubmit={async (e: FormEvent<HTMLFormElement>) => { e.preventDefault();
              try {
                if (role === 'customer') { await loginCustomer(email.trim().toLowerCase(), password); setRole('customer') }
                else { await loginProvider(email.trim().toLowerCase(), password); setRole('provider') }
                setMsgType('success');
                setMsg('Logged in successfully')
                const target = (() => {
                  if (role === 'customer' && nextUrl && nextUrl.startsWith('/')) return nextUrl
                  if (role === 'provider' && nextUrl && nextUrl.startsWith('/provider')) return nextUrl
                  return role === 'provider' ? '/provider/home' : '/dashboard'
                })()
                navigate(target, { replace: true })
              } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Login failed') }
            }}>
              <TextField label="Email" value={email} onChange={(e: ChangeEvent<HTMLInputElement>) => setEmail(e.target.value)} fullWidth required />
              <TextField label="Password" type="password" value={password} onChange={(e: ChangeEvent<HTMLInputElement>) => setPassword(e.target.value)} fullWidth required />
              <Button type="submit" variant="contained">Login</Button>
            </Stack>
          )}

          {role==='customer' && (
            <>
              <Stepper activeStep={step==='login'?0:step==='start'?0:step==='verify'?1:2} sx={{ mb: 2 }}>
                <Step><StepLabel>Start</StepLabel></Step>
                <Step><StepLabel>Verify</StepLabel></Step>
                <Step><StepLabel>Set Password</StepLabel></Step>
              </Stepper>
              {step === 'start' && (
                <Stack spacing={2}>
                  <TextField label="Email" value={email} onChange={(e: ChangeEvent<HTMLInputElement>) => setEmail(e.target.value)} fullWidth required />
                  <Button variant="contained" onClick={async () => { try { await api.customerRegisterStart(email.trim().toLowerCase()); setMsgType('info'); setMsg('OTP sent to email'); setStep('verify') } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Failed to send OTP') } }}>Send OTP</Button>
                </Stack>
              )}
              {step === 'verify' && (
                <Stack spacing={2}>
                  <TextField label="OTP" value={otp} onChange={(e: ChangeEvent<HTMLInputElement>) => setOtp(e.target.value)} required />
                  <Button variant="contained" onClick={async () => { try { const r = await api.customerRegisterVerify(email.trim().toLowerCase(), otp.trim()); setRegToken(r.registration_token); setMsgType('success'); setMsg('OTP verified'); setStep('setpass') } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Verification failed') } }}>Verify OTP</Button>
                </Stack>
              )}
              {step === 'setpass' && (
                <Stack spacing={2}>
                  <TextField label="Password" type="password" value={password} onChange={(e: ChangeEvent<HTMLInputElement>) => setPassword(e.target.value)} required />
                  <Button variant="contained" onClick={async () => { try { await api.customerRegisterSetPassword(email.trim().toLowerCase(), regToken.trim(), password); setMsgType('success'); setMsg('Registered, please login'); setStep('login') } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Failed to set password') } }}>Set Password</Button>
                </Stack>
              )}
            </>
          )}

          {role==='provider' && (
            <>
              <Stepper activeStep={step==='login'?0:step==='start'?0:step==='verify'?1:2} sx={{ mb: 2 }}>
                <Step><StepLabel>Start</StepLabel></Step>
                <Step><StepLabel>Verify</StepLabel></Step>
                <Step><StepLabel>Set Password</StepLabel></Step>
              </Stepper>
              {step === 'start' && (
                <Stack spacing={2}>
                  <TextField label="Email" value={email} onChange={(e: ChangeEvent<HTMLInputElement>) => setEmail(e.target.value)} fullWidth required />
                  <Button variant="contained" onClick={async () => { try { await api.providerRegisterStart(email.trim().toLowerCase()); setMsgType('info'); setMsg('OTP sent to email'); setStep('verify') } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Failed to send OTP') } }}>Send OTP</Button>
                </Stack>
              )}
              {step === 'verify' && (
                <Stack spacing={2}>
                  <TextField label="OTP" value={otp} onChange={(e: ChangeEvent<HTMLInputElement>) => setOtp(e.target.value)} required />
                  <Button variant="contained" onClick={async () => { try { const r = await api.providerRegisterVerify(email.trim().toLowerCase(), otp.trim()); setRegToken(r.registration_token); setMsgType('success'); setMsg('OTP verified'); setStep('setpass') } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Verification failed') } }}>Verify OTP</Button>
                </Stack>
              )}
              {step === 'setpass' && (
                <Stack spacing={2}>
                  <TextField label="Password" type="password" value={password} onChange={(e: ChangeEvent<HTMLInputElement>) => setPassword(e.target.value)} required />
                  <Button variant="contained" onClick={async () => { try { await api.providerRegisterSetPassword(email.trim().toLowerCase(), regToken.trim(), password); setMsgType('success'); setMsg('Registered, please login'); setStep('login') } catch (e: any) { setMsgType('error'); setMsg(e.message || 'Failed to set password') } }}>Set Password</Button>
                </Stack>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </Box>
  )
}

