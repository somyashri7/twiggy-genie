import { api } from './api'
import type { Profile, Diet } from '../types'

export const profileService = {
  get: () => api.get<Profile>('/api/profile').then(r => r.data),
  update: (data: Partial<{ name: string; city: string; address: string; diet: Diet; allergens: string[]; budget: number }>) =>
    api.put('/api/profile', data).then(r => r.data),
}
