import { api } from './api'
import type { Cart, OrderPreview } from '../types'

export const cartService = {
  get: () => api.get<Cart>('/api/cart').then(r => r.data),
  add: (dishId: string, quantity = 1) =>
    api.post('/api/cart/add', { dish_id: dishId, quantity }).then(r => r.data),
  update: (dishId: string, quantity: number) =>
    api.put(`/api/cart/items/${dishId}`, { dish_id: dishId, quantity }).then(r => r.data),
  remove: (dishId: string) =>
    api.delete(`/api/cart/items/${dishId}`).then(r => r.data),
  clear: () => api.delete('/api/cart').then(r => r.data),
  preview: () => api.post<OrderPreview>('/api/orders/preview').then(r => r.data),
  place: (confirmationId: string, highValueAcknowledged = false) =>
    api.post('/api/orders/place', {
      confirmation_id: confirmationId,
      customer_confirmed: true,
      high_value_acknowledged: highValueAcknowledged,
    }).then(r => r.data),
}
