import React, { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { api, getToken, setToken } from './api'

type Role = 'customer' | 'provider' | null

type AuthContextType = {
  token: string
  role: Role
  email: string
  setRole: (r: Role) => void
  loginCustomer: (email: string, password: string) => Promise<void>
  loginProvider: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [tokenState, setTokenState] = useState<string>(getToken())
  const [roleState, setRoleState] = useState<Role>(() => (sessionStorage.getItem('role') as Role) || null)
  const [emailState, setEmailState] = useState<string>(() => sessionStorage.getItem('email') || '')

  useEffect(() => { setToken(tokenState) }, [tokenState])
  useEffect(() => {
    if (roleState) sessionStorage.setItem('role', roleState)
    else sessionStorage.removeItem('role')
  }, [roleState])
  useEffect(() => {
    if (emailState) sessionStorage.setItem('email', emailState)
    else sessionStorage.removeItem('email')
  }, [emailState])

  const loginCustomer = async (email: string, password: string) => {
    const res = await api.customerLogin(email, password)
    setTokenState(res.access_token)
    setRoleState('customer')
    setEmailState(email)
  }

  const loginProvider = async (email: string, password: string) => {
    const res = await api.providerLogin(email, password)
    setTokenState(res.access_token)
    setRoleState('provider')
    setEmailState(email)
  }

  const logout = () => {
    setToken('')
    setTokenState('')
    setRoleState(null)
    setEmailState('')
  }

  const value = useMemo(() => ({
    token: tokenState,
    role: roleState,
    email: emailState,
    setRole: setRoleState,
    loginCustomer,
    loginProvider,
    logout,
  }), [tokenState, roleState, emailState])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

