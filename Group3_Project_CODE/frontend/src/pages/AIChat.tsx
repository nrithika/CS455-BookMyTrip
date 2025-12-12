import React, { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../lib/api'
import { Avatar, Box, Button, Card, CardContent, Chip, Divider, IconButton, InputAdornment, List, ListItem, ListItemAvatar, ListItemButton, ListItemText, Stack, TextField, ToggleButton, ToggleButtonGroup, Tooltip, Typography } from '@mui/material'
import { keyframes } from '@mui/system'
import SearchIcon from '@mui/icons-material/Search'
import SendIcon from '@mui/icons-material/Send'
import PageHeader from '../components/PageHeader'

type ChatMessage = {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: string[] | null
  created_at?: string
}

export default function AIChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [sessionId, setSessionId] = useState<string>('')
  const [sessions, setSessions] = useState<{ id: string, title?: string | null, updated_at?: string, last_message_at?: string | null }[]>([])
  const [sessionSearch, setSessionSearch] = useState('')
  const [mode, setMode] = useState<'assist' | 'web'>('assist')
  const [busy, setBusy] = useState(false)
  const endRef = useRef<HTMLDivElement | null>(null)

  const canSend = useMemo(() => input.trim().length > 0 && !busy, [input, busy])

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  useEffect(() => { loadSessions() }, [])

  const loadSessions = async () => {
    try {
      const res = await api.aiChatSessions()
      setSessions(res)
    } catch {}
  }

  const selectSession = async (sid: string) => {
    setSessionId(sid)
    try {
      const res = await api.aiChatSessionMessages(sid, 500)
      setMessages(res)
    } catch {
      setMessages([])
    }
  }

  const newSession = async () => {
    try {
      const s = await api.aiCreateChatSession()
      await loadSessions()
      await selectSession(s.id)
    } catch {}
  }

  const send = async () => {
    if (!canSend) return
    const userMsg: ChatMessage = { id: Math.random().toString(36).slice(2), role: 'user', content: input }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setBusy(true)
    try {
      const res = await api.aiChat(input, mode === 'web', sessionId || undefined)
      setSessionId(res.session_id)
      setMessages(res.messages)
      await loadSessions()
    } catch (e) {
      const err: ChatMessage = { id: Math.random().toString(36).slice(2), role: 'assistant', content: 'Sorry, AI chat is unavailable right now.' }
      setMessages((prev) => [...prev, err])
    } finally {
      setBusy(false)
    }
  }

  const quickAsk = async (text: string) => {
    setInput(text)
    // Send immediately
    const temp = text
    setTimeout(() => { setInput(temp); send() }, 0)
  }

  const filteredSessions = useMemo(() => {
    const q = sessionSearch.trim().toLowerCase()
    if (!q) return sessions
    return sessions.filter((s) => (s.title || 'New conversation').toLowerCase().includes(q))
  }, [sessions, sessionSearch])

  const dots = keyframes`
    0% { opacity: 0.2; }
    20% { opacity: 1; }
    100% { opacity: 0.2; }
  `

  return (
    <Box>
      <PageHeader title="AI Support" subtitle="Chat with our AI assistant" />
      <Card variant="outlined" sx={{ borderRadius: 3 }}>
        <CardContent>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
            <Box sx={{ width: { xs: '100%', md: 300 }, flexShrink: 0 }}>
              <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
                <Typography variant="overline" color="text.secondary">Conversations</Typography>
                <Button size="small" variant="outlined" onClick={newSession}>New</Button>
              </Stack>
              <Card variant="outlined" sx={{ borderRadius: 2 }}>
                <Box sx={{ p: 1 }}>
                  <TextField size="small" fullWidth placeholder="Search conversations" value={sessionSearch} onChange={(e)=> setSessionSearch(e.target.value)} InputProps={{ startAdornment: (<InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment>) }} />
                </Box>
                <Divider />
                <List disablePadding sx={{ maxHeight: 520, overflowY: 'auto' }}>
                  {filteredSessions.length === 0 ? (
                    <ListItem><ListItemText primary="No conversations yet" /></ListItem>
                  ) : filteredSessions.map((s) => (
                    <ListItem disablePadding key={s.id}>
                      <ListItemButton selected={sessionId === s.id} onClick={() => selectSession(s.id)}>
                        <ListItemAvatar><Avatar sx={{ width: 28, height: 28, bgcolor: 'primary.main', color: 'primary.contrastText' }}>AI</Avatar></ListItemAvatar>
                        <ListItemText primary={s.title || 'New conversation'} secondary={s.last_message_at ? new Date(s.last_message_at).toLocaleString() : undefined} />
                      </ListItemButton>
                    </ListItem>
                  ))}
                </List>
              </Card>
            </Box>

            <Divider flexItem orientation="vertical" sx={{ display: { xs: 'none', md: 'block' } }} />

            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Stack direction="row" spacing={1} alignItems="center">
                <Typography variant="overline" color="text.secondary">Mode</Typography>
                <ToggleButtonGroup size="small" exclusive value={mode} onChange={(_, v) => v && setMode(v)}>
                  <ToggleButton value="assist">Assistant</ToggleButton>
                  <ToggleButton value="web"><SearchIcon fontSize="small" sx={{ mr: 0.5 }} />Web + Cite</ToggleButton>
                </ToggleButtonGroup>
                {mode === 'web' ? <Chip size="small" label="Uses Tavily search" /> : null}
              </Stack>

              <Box sx={{ minHeight: 420, maxHeight: 560, overflowY: 'auto', p: 2, borderRadius: 2, mt: 1, background: (t)=> t.palette.mode==='light' ? 'linear-gradient(180deg, #fafafa, #fff)' : 'linear-gradient(180deg, rgba(255,255,255,0.03), rgba(255,255,255,0.06))' }}>
                {messages.length === 0 ? (
                  <Box sx={{ textAlign: 'center', py: 6 }}>
                    <Typography variant="h6" gutterBottom>Welcome to AI Support</Typography>
                    <Typography color="text.secondary" gutterBottom>Ask about bookings, refunds, policies, or trip details.</Typography>
                    <Stack direction="row" justifyContent="center" spacing={1} sx={{ mt: 2, flexWrap: 'wrap' }}>
                      <Button size="small" variant="outlined" onClick={()=> quickAsk('What is the refund policy for train bookings?')}>Refund policy</Button>
                      <Button size="small" variant="outlined" onClick={()=> quickAsk('Show my upcoming trips and their status')}>Upcoming trips</Button>
                      <Button size="small" variant="outlined" onClick={()=> quickAsk('How do I change a seat after booking?')}>Change seat</Button>
                      <Button size="small" variant="outlined" onClick={()=> quickAsk('What are baggage limits for flights?')}>Baggage limits</Button>
                    </Stack>
                  </Box>
                ) : (
                  <>
                    {messages.map((m) => (
                      <Stack key={m.id} direction="row" spacing={1.5} alignItems="flex-end" sx={{ mb: 1.5, justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
                        {m.role === 'assistant' && (
                          <Avatar sx={{ bgcolor: 'primary.main', color: 'primary.contrastText', width: 28, height: 28 }}>AI</Avatar>
                        )}
                        <Box sx={{ maxWidth: '78%', p: 1.2, borderRadius: 2, bgcolor: m.role === 'user' ? 'primary.main' : 'background.paper', color: m.role === 'user' ? 'primary.contrastText' : 'text.primary', boxShadow: 1 }}>
                          <Typography whiteSpace="pre-wrap">{m.content}</Typography>
                          {m.citations && m.citations.length > 0 ? (
                            <Box sx={{ mt: 1 }}>
                              <Typography variant="caption" color="text.secondary">References:</Typography>
                              {m.citations.map((c, i) => (
                                <Typography key={i} variant="caption" display="block">{c}</Typography>
                              ))}
                            </Box>
                          ) : null}
                          <Typography variant="caption" color={m.role === 'user' ? 'rgba(255,255,255,0.85)' : 'text.secondary'} sx={{ display: 'block', mt: 0.5, textAlign: 'right' }}>
                            {m.created_at ? new Date(m.created_at).toLocaleTimeString() : ''}
                          </Typography>
                        </Box>
                        {m.role === 'user' && (
                          <Avatar sx={{ bgcolor: 'grey.500', color: 'common.white', width: 28, height: 28 }}>You</Avatar>
                        )}
                      </Stack>
                    ))}
                    {busy && (
                      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 1.5 }}>
                        <Avatar sx={{ bgcolor: 'primary.main', color: 'primary.contrastText', width: 28, height: 28 }}>AI</Avatar>
                        <Box sx={{ p: 1, px: 1.5, borderRadius: 2, bgcolor: 'background.paper', boxShadow: 1, display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
                          <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: 'text.secondary', animation: `${dots} 1.4s infinite both` }} />
                          <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: 'text.secondary', animation: `${dots} 1.4s infinite both`, animationDelay: '0.2s' }} />
                          <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: 'text.secondary', animation: `${dots} 1.4s infinite both`, animationDelay: '0.4s' }} />
                        </Box>
                      </Stack>
                    )}
                  </>
                )}
                <div ref={endRef} />
              </Box>

              <TextField
                fullWidth
                placeholder={mode === 'web' ? 'Ask with web results...' : 'Ask the assistant...'}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
                InputProps={{
                  endAdornment: (
                    <InputAdornment position="end">
                      <Tooltip title="Send">
                        <span>
                          <IconButton color="primary" onClick={send} disabled={!canSend}><SendIcon /></IconButton>
                        </span>
                      </Tooltip>
                    </InputAdornment>
                  ),
                }}
                sx={{ mt: 1 }}
              />

              <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                <Button size="small" variant="text" onClick={() => setMessages([])}>Clear</Button>
                <Button size="small" variant="text" onClick={() => setMode('web')} startIcon={<SearchIcon />}>Enable citations</Button>
              </Stack>
            </Box>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  )
}


