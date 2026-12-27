import { api } from './api'
import type { Diet } from '../types'

export interface SignupData {
  name: string
  email: string
  password: string
  city: string
  address?: string
  diet: Diet
  allergens: string[]
  budget: number
}

export interface AuthResponse {
  message: string
  token: string
  user_id: number
}

export const authService = {
  signup: (data: SignupData) => api.post<AuthResponse>('/api/auth/signup', data).then(r => r.data),
  login: (email: string, password: string) =>
    api.post<AuthResponse>('/api/auth/login', { email, password }).then(r => r.data),
}
