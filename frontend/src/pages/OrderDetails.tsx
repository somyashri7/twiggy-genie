import { useCallback, useEffect, useState } from 'react'
import { Check, Package, Truck, Utensils } from 'lucide-react'
import { useParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { orderService } from '../services/orderService'
import type { Order } from '../types'

const stages = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export default function OrderDetails() {
  const { orderNumber } = useParams()
  const [order, setOrder] = useState<Order | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    if (!orderNumber) return
    try {
      setOrder(await orderService.track(orderNumber))
    } finally {
      setLoading(false)
    }
  }, [orderNumber])

  useEffect(() => {
    if (!orderNumber) return
    let active = true
    orderService.track(orderNumber)
      .then(data => {
        if (active) setOrder(data)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [orderNumber])

  const cancel = async () => {
    if (!orderNumber) return
    try {
      await orderService.cancel(orderNumber)
      toast.success('Order cancelled')
      await load()
    } catch (error) {
      toast.error((error as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'Could not cancel order')
    }
  }

  if (loading) return <div className="order-loading" />
  if (!order) return <div className="empty-state"><h3>Order not found</h3></div>

  const activeIndex = stages.indexOf(order.status)
  return (
    <div className="order-details">
      <div className="page-heading"><div><span className="eyebrow">Order details</span><h1>{order.order_number}</h1></div><span className={`order-status ${order.status.toLowerCase()}`}>{order.status.replaceAll('_', ' ')}</span></div>
      <div className="tracking-layout">
        <section className="tracking-card">
          <h2>Tracking</h2>
          <div className="timeline">
            {stages.map((stage, index) => {
              const complete = stage === 'CANCELLED' ? false : index <= activeIndex
              const Icon = index === 0 ? Package : index === 2 ? Utensils : index === 3 ? Truck : Check
              return <div className={`timeline-step ${complete ? 'complete' : ''}`} key={stage}><div className="timeline-icon"><Icon size={17} /></div><div><strong>{stage.replaceAll('_', ' ')}</strong>{complete && <small>{index === activeIndex ? 'Current status' : 'Complete'}</small>}</div></div>
            })}
          </div>
          {order.status === 'PLACED' && <button className="danger-button" onClick={cancel}>Cancel order</button>}
          {order.status === 'CANCELLED' && <p className="cancelled-note">This order was cancelled.</p>}
        </section>
        <aside className="order-summary">
          <h2>Items</h2>
          {order.items.map(item => <div className="summary-row" key={item.dish_id}><span>{item.quantity}× {item.name}</span><strong>₹{item.subtotal}</strong></div>)}
          <div className="total-row"><span>Total</span><strong>₹{order.total}</strong></div>
        </aside>
      </div>
    </div>
  )
}
