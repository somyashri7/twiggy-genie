import { api } from './api'
import type { Order } from '../types'

export const orderService = {
  list: () => api.get<{ orders: Order[] }>('/api/orders').then(r => r.data),
  track: (orderNumber: string) => api.get<Order>(`/api/orders/${orderNumber}`).then(r => r.data),
  cancel: (orderNumber: string) =>
    api.post<{ message: string; order_number: string; status: string }>(`/api/orders/${orderNumber}/cancel`).then(r => r.data),
}
