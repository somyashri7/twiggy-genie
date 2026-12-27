import { createContext, useContext, useEffect, useState } from 'react'
import type { Profile } from '../types'
import { profileService } from '../services/profileService'

interface AuthContextValue {
  token: string | null
  profile: Profile | null
  isAuthenticated: boolean
  setSession: (token: string) => Promise<void>
  refreshProfile: () => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('twiggy_token'))
  const [profile, setProfile] = useState<Profile | null>(null)

  const refreshProfile = async () => {
    if (!localStorage.getItem('twiggy_token')) return
    try {
      setProfile(await profileService.get())
    } catch {
      setProfile(null)
    }
  }

  useEffect(() => {
    if (token) void refreshProfile()
  }, [token])

  const setSession = async (nextToken: string) => {
    localStorage.setItem('twiggy_token', nextToken)
    setToken(nextToken)
  }

  const logout = () => {
    localStorage.removeItem('twiggy_token')
    sessionStorage.removeItem('twiggy_agent_messages')
    sessionStorage.removeItem('twiggy_agent_conversation_id')
    setToken(null)
    setProfile(null)
  }

  return (
    <AuthContext.Provider value={{ token, profile, isAuthenticated: Boolean(token), setSession, refreshProfile, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}
