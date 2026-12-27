import { api } from './api'
import type { Restaurant, Dish } from '../types'

export interface RestaurantSearchParams {
  city: string
  diet?: string
  max_price?: number
  allergens?: string[]
  min_rating?: number
  cuisine?: string
  search?: string
  max_delivery_time?: number
  veg_type?: 'veg' | 'nonveg' | 'egg'
}

export const restaurantService = {
  search: (params: RestaurantSearchParams) =>
    api.get<{ total: number; restaurants: Restaurant[] }>('/restaurants/search', {
      params: new URLSearchParams(
        Object.entries(params).flatMap(([key, value]) => {
          if (value === undefined || value === null || value === '') return []
          return Array.isArray(value)
            ? value.map(item => [key, String(item)])
            : [[key, String(value)]]
        }),
      ),
    }).then(r => r.data),
  getMenu: (restaurantId: string) =>
    api.get<{ restaurant: Restaurant; total_dishes: number; menu: Dish[] }>(`/restaurants/${restaurantId}/menu`).then(r => r.data),
}
