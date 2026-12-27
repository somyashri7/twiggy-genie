import { Flame, Leaf, Minus, Plus, Star, Utensils } from 'lucide-react'
import { useState } from 'react'
import toast from 'react-hot-toast'
import { useCart } from '../../context/CartContext'
import { getErrorMessage } from '../../services/api'
import type { Dish } from '../../types'

export default function DishCard({ dish }: { dish: Dish }) {
  const { cart, addToCart, updateQuantity } = useCart()
  const [pending, setPending] = useState(false)
  const cartItem = cart.items.find(item => item.dish_id === dish.id)

  const add = async () => {
    setPending(true)
    try {
      await addToCart(dish.id, 1)
      toast.success(`${dish.name} added to your cart`)
    } catch (error) {
      toast.error(getErrorMessage(error, 'Could not add this dish to your cart.'))
    } finally {
      setPending(false)
    }
  }

  const changeQuantity = async (quantity: number) => {
    setPending(true)
    try {
      await updateQuantity(dish.id, quantity)
    } catch (error) {
      toast.error(getErrorMessage(error, 'Could not update this cart item.'))
    } finally {
      setPending(false)
    }
  }

  const spiceLevel = typeof dish.spice_level === 'number' ? Math.max(0, Math.min(dish.spice_level, 5)) : null
  return (
    <article className="assistant-dish-card">
      <div className="assistant-dish-art">
        {dish.image_url
          ? <img src={dish.image_url} alt="" loading="lazy" />
          : <div className="food-art-placeholder dish-placeholder"><Utensils size={25} /><span>Dish preview</span></div>}
        <span className={`diet-mark ${dish.veg_type}`}><i />{dish.veg_type === 'nonveg' ? 'Non-veg' : dish.veg_type === 'egg' ? 'Egg' : 'Veg'}</span>
      </div>
      <div className="assistant-dish-info">
        <div className="assistant-dish-heading">
          <div><h3>{dish.name}</h3>{typeof dish.rating === 'number' && <span className="dish-rating-line"><Star size={13} fill="currentColor" />{dish.rating.toFixed(1)}</span>}</div>
          <strong>₹{dish.price}</strong>
        </div>
        {dish.description && <p className="assistant-dish-description">{dish.description}</p>}
        <div className="assistant-dish-details">
          {spiceLevel !== null && <span><Flame size={13} />Spice {spiceLevel}/5</span>}
          {dish.jain_friendly && <span className="jain-label"><Leaf size={13} />Jain-friendly</span>}
          {dish.allergens?.length > 0 && <span className="allergen-label">Contains {dish.allergens.join(', ')}</span>}
        </div>
        {cartItem ? (
          <div className="assistant-quantity-control">
            <button disabled={pending} onClick={() => void changeQuantity(cartItem.quantity - 1)} aria-label={`Decrease ${dish.name} quantity`}><Minus size={15} /></button>
            <span>{cartItem.quantity} in cart</span>
            <button disabled={pending} onClick={() => void changeQuantity(cartItem.quantity + 1)} aria-label={`Increase ${dish.name} quantity`}><Plus size={15} /></button>
          </div>
        ) : (
          <button className="assistant-add-button" disabled={pending || !dish.id} onClick={() => void add()}>
            {pending ? 'Adding…' : 'Add to cart'}<Plus size={15} />
          </button>
        )}
      </div>
    </article>
  )
}
