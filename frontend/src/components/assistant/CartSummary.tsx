import { Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { useCart } from '../../context/CartContext'
import { getErrorMessage } from '../../services/api'
import type { Cart } from '../../types'

export default function CartSummary({ value }: { value?: Cart }) {
  const context = useCart()
  const cart = value || context.cart
  const { loading, setIsOpen, updateQuantity, removeItem } = context
  const navigate = useNavigate()

  const update = async (dishId: string, quantity: number) => {
    try {
      await updateQuantity(dishId, quantity)
    } catch (error) {
      toast.error(getErrorMessage(error, 'Could not update your cart.'))
    }
  }

  const remove = async (dishId: string) => {
    try {
      await removeItem(dishId)
      toast.success('Item removed from cart')
    } catch (error) {
      toast.error(getErrorMessage(error, 'Could not remove this item.'))
    }
  }

  return (
    <section className="assistant-cart-summary">
      <div className="assistant-cart-title"><span><ShoppingBag size={15} />Your cart</span><b>{cart.items.reduce((sum, item) => sum + item.quantity, 0)}</b></div>
      {cart.items.length === 0 ? (
        <p className="assistant-cart-empty">Your cart is empty. Add a dish to get started.</p>
      ) : (
        <>
          {cart.restaurant?.name && <div className="assistant-cart-restaurant">{cart.restaurant.name}</div>}
          <div className="assistant-cart-items">
            {cart.items.slice(0, 3).map(item => (
              <div className="assistant-cart-item" key={item.dish_id}>
                <div className="assistant-cart-item-name"><strong>{item.name}</strong><span>₹{item.subtotal}</span></div>
                <div className="assistant-cart-item-actions">
                  <button disabled={loading} onClick={() => void update(item.dish_id, item.quantity - 1)} aria-label={`Decrease ${item.name}`}><Minus size={12} /></button>
                  <span>{item.quantity}</span>
                  <button disabled={loading} onClick={() => void update(item.dish_id, item.quantity + 1)} aria-label={`Increase ${item.name}`}><Plus size={12} /></button>
                  <button className="cart-remove" disabled={loading} onClick={() => void remove(item.dish_id)} aria-label={`Remove ${item.name}`}><Trash2 size={12} /></button>
                </div>
              </div>
            ))}
          </div>
          {cart.items.length > 3 && <small className="assistant-cart-more">and {cart.items.length - 3} more item(s)</small>}
          <div className="assistant-cart-total"><span>Total</span><strong>₹{cart.total}</strong></div>
          <button className="assistant-view-cart" onClick={() => setIsOpen(true)}>View cart</button>
          <button className="assistant-proceed-cart" onClick={() => { setIsOpen(false); navigate('/orders/preview') }}>Proceed to preview</button>
        </>
      )}
    </section>
  )
}
