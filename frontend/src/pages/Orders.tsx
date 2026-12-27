import { useEffect, useState } from 'react'
import { ArrowRight, PackageCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { orderService } from '../services/orderService'
import type { Order } from '../types'

export default function Orders() {
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    orderService.list().then(result => setOrders(result.orders)).finally(() => setLoading(false))
  }, [])

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">Order history</span><h1>Your orders</h1></div></div>
      {loading ? <div className="order-loading" /> : orders.length ? (
        <div className="orders-grid">
          {orders.map(order => (
            <Link className="order-card" to={`/orders/${order.order_number}`} key={order.order_number}>
              <div className={`order-status ${order.status.toLowerCase()}`}><PackageCheck size={18} /><span>{order.status.replaceAll('_', ' ')}</span></div>
              <div className="order-card-main"><small>{order.order_number}</small><h3>{typeof order.restaurant === 'string' ? order.restaurant : order.restaurant?.name || 'Restaurant order'}</h3><p>{order.items.map(item => `${item.quantity}× ${item.name}`).join(', ')}</p></div>
              <div className="order-card-footer"><strong>₹{order.total}</strong><span>View details <ArrowRight size={15} /></span></div>
            </Link>
          ))}
        </div>
      ) : <div className="empty-state"><h3>No orders yet</h3><p>Once you place an order, it will appear here.</p><Link className="primary-button" to="/restaurants">Explore restaurants</Link></div>}
    </div>
  )
}
