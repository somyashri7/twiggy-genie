import { CheckCircle2, PackageCheck } from 'lucide-react'
import type { Order } from '../../types'

interface StatusResult {
  order_number?: string
  status?: string
  message?: string
  total?: number
  items?: Order['items']
}

export default function OrderStatusCard({ order }: { order: StatusResult }) {
  return (
    <section className="assistant-order-status">
      <span className="assistant-order-status-icon">{order.status === 'DELIVERED' ? <CheckCircle2 size={19} /> : <PackageCheck size={19} />}</span>
      <div className="assistant-order-status-main">
        <small>{order.message || 'Order update'}</small>
        <strong>{order.status?.replaceAll('_', ' ') || 'Status unavailable'}</strong>
        {order.order_number && <span>{order.order_number}</span>}
        {typeof order.total === 'number' && <span>Total · ₹{order.total}</span>}
        {Array.isArray(order.items) && order.items.length > 0 && <span>{order.items.map(item => `${item.quantity}× ${item.name}`).join(' · ')}</span>}
      </div>
    </section>
  )
}
