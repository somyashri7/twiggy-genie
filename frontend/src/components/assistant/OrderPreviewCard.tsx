import { AlertTriangle, ArrowRight, CheckCircle2 } from 'lucide-react'
import { useState } from 'react'
import type { OrderPreview } from '../../types'

interface Props {
  preview: OrderPreview
  onConfirm: (highValueAcknowledged: boolean) => void
  loading?: boolean
}

export default function OrderPreviewCard({ preview, onConfirm, loading = false }: Props) {
  const [acknowledged, setAcknowledged] = useState(false)
  const highValue = preview.requires_extra_confirmation === true || preview.total > 2000
  return (
    <section className="assistant-order-preview">
      <div className="assistant-order-preview-head"><span className="preview-check"><CheckCircle2 size={18} /></span><div><small>Order preview</small><h3>{preview.restaurant}</h3></div></div>
      {highValue && <div className="assistant-high-value-note"><AlertTriangle size={16} /><span>This order is over ₹2,000. Please confirm the full amount to continue.</span></div>}
      <div className="assistant-preview-items">
        {(Array.isArray(preview.items) ? preview.items : []).map((item, index) => (
          <div className="assistant-preview-item" key={`${item.dish_id}-${index}`}><span>{item.quantity} × {item.name}</span><strong>₹{item.subtotal}</strong></div>
        ))}
      </div>
      <div className="assistant-preview-total"><span>Total</span><strong>₹{preview.total}</strong></div>
      {highValue && <label className="assistant-high-value-check"><input type="checkbox" checked={acknowledged} onChange={event => setAcknowledged(event.target.checked)} /><span>I explicitly confirm this order above ₹2,000.</span></label>}
      <button className="assistant-confirm-order" disabled={loading || (highValue && !acknowledged)} onClick={() => onConfirm(acknowledged)}>
        {loading ? 'Sending confirmation…' : 'Confirm and place order'}<ArrowRight size={15} />
      </button>
      <small className="assistant-preview-expiry">This preview expires in {preview.expires_in_minutes} minutes.</small>
    </section>
  )
}
