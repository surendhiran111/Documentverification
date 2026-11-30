import React, { createContext, useContext, useEffect, useState } from 'react'
import { apiFetch, clearStoredSession, getStoredToken, setStoredSession } from '../api/client'
import type { TokenResponse, User } from '../types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (payload: {
    email: string
    full_name: string
    password: string
    role: 'candidate' | 'recruiter'
    organization?: string
  }) => Promise<User>
  logout: () => void
  refreshMe: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refreshMe = async () => {
    const token = getStoredToken()
    if (!token) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const me = await apiFetch<User>('/api/auth/me')
      setUser(me)
    } catch {
      clearStoredSession()
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshMe()
  }, [])

  const login = async (email: string, password: string) => {
    const res = await apiFetch<TokenResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    setStoredSession(res.access_token, res.user)
    setUser(res.user)
    return res.user
  }

  const register = async (payload: {
    email: string
    full_name: string
    password: string
    role: 'candidate' | 'recruiter'
    organization?: string
  }) => {
    const res = await apiFetch<TokenResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    setStoredSession(res.access_token, res.user)
    setUser(res.user)
    return res.user
  }

  const logout = () => {
    clearStoredSession()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshMe }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
