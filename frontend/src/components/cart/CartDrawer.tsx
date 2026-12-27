import { Minus, Plus, Trash2, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { useCart } from '../../context/CartContext'

export default function CartDrawer() {
  const { cart, isOpen, setIsOpen, updateQuantity, removeItem, clearCart } = useCart()
  const navigate = useNavigate()

  if (!isOpen) return null

  const changeQuantity = async (dishId: string, quantity: number) => {
    try {
      await updateQuantity(dishId, quantity)
    } catch (error) {
      toast.error((error as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'Could not update cart')
    }
  }

  return (
    <div className="drawer-backdrop" onMouseDown={() => setIsOpen(false)}>
      <aside className="cart-drawer" onMouseDown={event => event.stopPropagation()}>
        <div className="drawer-header">
          <div>
            <span className="eyebrow">Your order</span>
            <h2>Cart</h2>
          </div>
          <button className="icon-button" onClick={() => setIsOpen(false)} aria-label="Close cart"><X size={20} /></button>
        </div>
        {cart.items.length === 0 ? (
          <div className="empty-state">
            <ShoppingBagPlaceholder />
            <h3>Your cart is waiting</h3>
            <p>Explore dishes and add something delicious.</p>
          </div>
        ) : (
          <>
            {cart.restaurant && <div className="cart-restaurant">{cart.restaurant.name}</div>}
            <div className="cart-items">
              {cart.items.map(item => (
                <div className="cart-item" key={item.dish_id}>
                  <div>
                    <strong>{item.name}</strong>
                    <span>₹{item.price} each</span>
                  </div>
                  <div className="quantity">
                    <button onClick={() => changeQuantity(item.dish_id, item.quantity - 1)}><Minus size={14} /></button>
                    <span>{item.quantity}</span>
                    <button onClick={() => changeQuantity(item.dish_id, item.quantity + 1)}><Plus size={14} /></button>
                  </div>
                  <button className="remove-button" onClick={() => removeItem(item.dish_id)} aria-label={`Remove ${item.name}`}>
                    <Trash2 size={16} />
                  </button>
                </div>
              ))}
            </div>
            <div className="drawer-footer">
              <div className="total-row"><span>Subtotal</span><strong>₹{cart.total}</strong></div>
              <button className="primary-button full" onClick={() => { setIsOpen(false); navigate('/orders/preview') }}>
                Review order
              </button>
              <button className="text-button" onClick={() => clearCart()}>Clear cart</button>
            </div>
          </>
        )}
      </aside>
    </div>
  )
}

function ShoppingBagPlaceholder() {
  return <div className="empty-icon">TG</div>
}
