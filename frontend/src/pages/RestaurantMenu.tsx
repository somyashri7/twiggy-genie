import { useEffect, useState } from 'react'
import { Leaf, Minus, Plus, Star } from 'lucide-react'
import { useParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { restaurantService } from '../services/restaurantService'
import { useCart } from '../context/CartContext'
import type { Restaurant, Dish } from '../types'

export default function RestaurantMenu() {
  const { restaurantId } = useParams()
  const { addToCart } = useCart()
  const [restaurant, setRestaurant] = useState<Restaurant | null>(null)
  const [menu, setMenu] = useState<Dish[]>([])
  const [quantities, setQuantities] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!restaurantId) return
    restaurantService.getMenu(restaurantId).then(result => {
      setRestaurant(result.restaurant)
      setMenu(result.menu)
    }).finally(() => setLoading(false))
  }, [restaurantId])

  const addDish = async (dish: Dish) => {
    try {
      await addToCart(dish.id, quantities[dish.id] || 1)
      toast.success(`${dish.name} added to cart`)
    } catch (error) {
      toast.error((error as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'Could not add dish')
    }
  }

  if (loading) return <div className="skeleton-menu" />
  if (!restaurant) return <div className="empty-state"><h3>Restaurant unavailable</h3></div>

  return (
    <div className="menu-page">
      <section className="restaurant-hero" style={{ backgroundImage: 'linear-gradient(90deg, rgba(53,40,32,.92), rgba(53,40,32,.2)), url(https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=1400&q=85)' }}>
        <div><span className="eyebrow light">{restaurant.cuisine}</span><h1>{restaurant.name}</h1><p>{restaurant.description}</p><div className="restaurant-meta"><b><Star size={15} fill="currentColor" /> {restaurant.rating}</b><span>{restaurant.open_hours}</span><span>{restaurant.is_open ? 'Open now' : 'Closed'}</span></div></div>
      </section>
      <div className="menu-heading"><div><span className="eyebrow">The menu</span><h2>What are you craving?</h2></div><span>{menu.length} dishes</span></div>
      <div className="menu-grid">
        {menu.map(dish => (
          <article className="dish-card" key={dish.id}>
            <div className="dish-top"><span className={`veg-label ${dish.veg_type}`}>{dish.veg_type === 'veg' ? <Leaf size={12} /> : null}{dish.veg_type}</span><span className="dish-rating"><Star size={13} fill="currentColor" />{dish.rating}</span></div>
            <h3>{dish.name}</h3>
            <p>{dish.description || `${dish.prep_minutes} min · Spice level ${dish.spice_level}/5`}</p>
            {dish.allergens?.length > 0 && <small className="allergen">Contains: {dish.allergens.join(', ')}</small>}
            <div className="dish-footer"><strong>₹{dish.price}</strong><div className="dish-actions"><div className="quantity small"><button onClick={() => setQuantities({ ...quantities, [dish.id]: Math.max(1, (quantities[dish.id] || 1) - 1) })}><Minus size={13} /></button><span>{quantities[dish.id] || 1}</span><button onClick={() => setQuantities({ ...quantities, [dish.id]: Math.min(20, (quantities[dish.id] || 1) + 1) })}><Plus size={13} /></button></div><button className="add-button" onClick={() => addDish(dish)}>Add</button></div></div>
          </article>
        ))}
      </div>
    </div>
  )
}
