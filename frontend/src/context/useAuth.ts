import { createContext, useContext } from 'react'
import type { Profile } from '../types'

export interface AuthContextValue {
  token: string | null
  profile: Profile | null
  isAuthenticated: boolean
  setSession: (token: string) => Promise<void>
  refreshProfile: () => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}
