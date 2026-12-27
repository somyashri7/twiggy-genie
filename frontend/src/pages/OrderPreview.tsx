import { useEffect, useState } from 'react'
import { AlertTriangle, ArrowLeft, Check } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { cartService } from '../services/cartService'
import { useCart } from '../context/CartContext'
import type { OrderPreview as OrderPreviewType } from '../types'

export default function OrderPreview() {
  const [preview, setPreview] = useState<OrderPreviewType | null>(null)
  const [loading, setLoading] = useState(true)
  const [placing, setPlacing] = useState(false)
  const [acknowledged, setAcknowledged] = useState(false)
  const navigate = useNavigate()
  const { refreshCart } = useCart()

  useEffect(() => {
    cartService.preview().then(setPreview).catch(error => toast.error(error.response?.data?.detail || 'Could not preview order')).finally(() => setLoading(false))
  }, [])

  const place = async () => {
    if (!preview) return
    if (preview.requires_extra_confirmation && !acknowledged) {
      toast.error('Please acknowledge the high-value order')
      return
    }
    setPlacing(true)
    try {
      const result = await cartService.place(preview.confirmation_id, acknowledged)
      await refreshCart()
      toast.success('Order placed successfully')
      navigate(`/orders/${result.order_number}`)
    } catch (error) {
      toast.error((error as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'Could not place order')
    } finally {
      setPlacing(false)
    }
  }

  if (loading) return <div className="order-loading" />
  if (!preview) return <div className="empty-state"><h3>Order cannot be previewed</h3><p>Your cart may be empty or the restaurant may be closed.</p><Link className="primary-button" to="/restaurants">Explore restaurants</Link></div>

  return (
    <div className="preview-page">
      <Link className="back-link" to="/restaurants"><ArrowLeft size={16} />Continue browsing</Link>
      <div className="preview-layout">
        <section className="preview-card">
          <span className="eyebrow">One last look</span><h1>Confirm your order</h1>
          {preview.requires_extra_confirmation && <div className="warning-banner"><AlertTriangle size={20} /><div><strong>High-value order</strong><p>This order is above ₹2,000 and requires your explicit approval.</p></div></div>}
          <h3>{preview.restaurant}</h3>
          <div className="preview-items">{preview.items.map(item => <div className="summary-row" key={item.dish_id}><span>{item.quantity}× {item.name}</span><strong>₹{item.subtotal}</strong></div>)}</div>
          {preview.requires_extra_confirmation && <label className="acknowledge"><input type="checkbox" checked={acknowledged} onChange={event => setAcknowledged(event.target.checked)} /><span>I understand this order totals ₹{preview.total}.</span></label>}
          <button className="primary-button full" disabled={placing} onClick={place}><Check size={18} />{placing ? 'Placing order…' : 'Place order'}</button>
        </section>
        <aside className="preview-summary"><span className="eyebrow">Summary</span><div className="total-row"><span>Final amount</span><strong>₹{preview.total}</strong></div><p>Confirmation expires in {preview.expires_in_minutes} minutes.</p></aside>
      </div>
    </div>
  )
}
