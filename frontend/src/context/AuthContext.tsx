import { useCallback, useEffect, useState } from 'react'
import type { Profile } from '../types'
import { profileService } from '../services/profileService'
import { AuthContext } from './useAuth'

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('twiggy_token'))
  const [profile, setProfile] = useState<Profile | null>(null)

  const refreshProfile = useCallback(async () => {
    if (!localStorage.getItem('twiggy_token')) return
    try {
      setProfile(await profileService.get())
    } catch {
      setProfile(null)
    }
  }, [])

  useEffect(() => {
    if (!token) return
    let active = true
    profileService.get()
      .then(data => {
        if (active) setProfile(data)
      })
      .catch(() => {
        if (active) setProfile(null)
      })
    return () => {
      active = false
    }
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
