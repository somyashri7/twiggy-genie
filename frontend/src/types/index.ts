export type Diet = 'veg' | 'jain' | 'eggetarian' | 'nonveg'

export interface Profile {
  user_id: number
  name: string
  email: string
  city: string
  address: string
  diet: Diet
  allergens: string[]
  budget: number
}

export interface Restaurant {
  id: string
  name: string
  city: string
  cuisine: string
  description: string
  lat: number
  lng: number
  rating: number
  open_hours: string
  is_open: boolean
  price_band: number
  image_url?: string | null
  distance_km?: number | null
  distance_reference?: string | null
  delivery_time_minutes?: number | null
  delivery_time_source?: string | null
}

export interface Dish {
  id: string
  restaurant_id: string
  name: string
  description?: string
  veg_type: 'veg' | 'nonveg' | 'egg'
  jain_friendly: boolean
  spice_level: number
  allergens: string[]
  price: number
  prep_minutes: number
  rating: number
  image_url?: string | null
}

export interface CartItem {
  dish_id: string
  name: string
  price: number
  quantity: number
  subtotal: number
}

export interface Cart {
  restaurant?: Restaurant
  items: CartItem[]
  total: number
}

export interface OrderPreview {
  message: string
  confirmation_id: string
  restaurant: string
  items: CartItem[]
  total: number
  currency: string
  expires_in_minutes: number
  requires_extra_confirmation?: boolean
}

export interface Order {
  order_number: string
  restaurant?: Restaurant | string
  items: CartItem[]
  total: number
  status: string
  created_at?: string
}
