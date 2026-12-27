import { useEffect, useState } from 'react'
import { Clock3, Leaf, Minus, Plus, Search, Star } from 'lucide-react'
import { useParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { restaurantService } from '../services/restaurantService'
import { useCart } from '../context/CartContext'
import { getErrorMessage } from '../services/api'
import DishImage from '../components/DishImage'
import type { Restaurant, Dish } from '../types'

export default function RestaurantMenu() {
  const { restaurantId } = useParams()
  const { addToCart } = useCart()
  const [restaurant, setRestaurant] = useState<Restaurant | null>(null)
  const [menu, setMenu] = useState<Dish[]>([])
  const [quantities, setQuantities] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)
  const [menuSearch, setMenuSearch] = useState('')
  const [dietFilter, setDietFilter] = useState<'all' | 'veg' | 'egg' | 'nonveg'>('all')

  useEffect(() => {
    if (!restaurantId) return
    restaurantService.getMenu(restaurantId).then(result => {
      setRestaurant(result.restaurant)
      setMenu(result.menu)
    }).catch(error => {
      toast.error(getErrorMessage(error, 'Could not load this restaurant menu.'))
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

  const visibleDishes = menu.filter(dish =>
    (dietFilter === 'all' || dish.veg_type === dietFilter) &&
    (!menuSearch || `${dish.name} ${dish.description || ''}`.toLowerCase().includes(menuSearch.toLowerCase())),
  )

  return (
    <div className="menu-page">
      <section
        className="restaurant-hero"
        aria-label={`${restaurant.name} restaurant`}
        style={restaurant.image_url ? { backgroundImage: `linear-gradient(90deg,rgba(25,26,29,.86),rgba(25,26,29,.2)),url("${restaurant.image_url}")` } : undefined}
      >
        <div><span className="eyebrow light">{restaurant.cuisine}</span><h1>{restaurant.name}</h1><p>{restaurant.description}</p><div className="restaurant-meta"><b><Star size={15} fill="currentColor" /> {restaurant.rating}</b><span>{restaurant.open_hours}</span><span>{restaurant.is_open ? 'Open now' : 'Closed'}</span>{typeof restaurant.delivery_time_minutes === 'number' && <span><Clock3 size={14} />{restaurant.delivery_time_source === 'city_center_estimate' ? '~' : ''}{restaurant.delivery_time_minutes} min{restaurant.delivery_time_source === 'city_center_estimate' ? ' est.' : ''}</span>}</div></div>
      </section>
      <div className="menu-heading"><div><span className="eyebrow">The menu</span><h2>What are you craving?</h2></div><span>{visibleDishes.length} of {menu.length} dishes</span></div>
      <div className="menu-toolbar">
        <label className="menu-search"><Search size={17} /><input value={menuSearch} onChange={event => setMenuSearch(event.target.value)} placeholder="Search this menu" aria-label="Search this menu" /></label>
        <div className="menu-diet-filters" aria-label="Filter dishes by dietary type">
          {(['all', 'veg', 'egg', 'nonveg'] as const).map(filter => (
            <button className={dietFilter === filter ? 'active' : ''} key={filter} onClick={() => setDietFilter(filter)}>
              {filter === 'all' ? 'All dishes' : filter === 'nonveg' ? 'Non-veg' : filter === 'egg' ? 'Egg' : 'Vegetarian'}
            </button>
          ))}
        </div>
      </div>
      <div className="menu-grid">
        {visibleDishes.map(dish => (
          <article className="dish-card" key={dish.id}>
            <DishImage dish={dish} className="menu-dish-image" alt={dish.name} />
            <div className="dish-top"><span className={`veg-label ${dish.veg_type}`}>{dish.veg_type === 'veg' ? <Leaf size={12} /> : null}{dish.veg_type === 'nonveg' ? 'Non-veg' : dish.veg_type === 'egg' ? 'Egg' : 'Veg'}</span><span className="dish-rating"><Star size={13} fill="currentColor" />{dish.rating}</span></div>
            <h3>{dish.name}</h3>
            <p>{dish.description || `${dish.prep_minutes} min · Spice level ${dish.spice_level}/5`}</p>
            {dish.allergens?.length > 0 && <small className="allergen">Contains: {dish.allergens.join(', ')}</small>}
            <div className="dish-footer"><strong>₹{dish.price}</strong><div className="dish-actions"><div className="quantity small"><button onClick={() => setQuantities({ ...quantities, [dish.id]: Math.max(1, (quantities[dish.id] || 1) - 1) })}><Minus size={13} /></button><span>{quantities[dish.id] || 1}</span><button onClick={() => setQuantities({ ...quantities, [dish.id]: Math.min(20, (quantities[dish.id] || 1) + 1) })}><Plus size={13} /></button></div><button className="add-button" onClick={() => addDish(dish)}>Add</button></div></div>
          </article>
        ))}
      </div>
      {!visibleDishes.length && <div className="empty-state inline"><h3>No dishes found</h3><p>Try another search or dietary filter.</p></div>}
    </div>
  )
}
