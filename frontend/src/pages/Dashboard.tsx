import { ArrowRight, Bot, Clock3, MapPin, Search, Sparkles, Star } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { useAuth } from '../context/AuthContext'
import { restaurantService } from '../services/restaurantService'
import { orderService } from '../services/orderService'
import { getErrorMessage } from '../services/api'
import type { Restaurant, Order } from '../types'

export default function Dashboard() {
  const { profile } = useAuth()
  const navigate = useNavigate()
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)
  const [orderLoading, setOrderLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [selectedCity, setSelectedCity] = useState<string>()
  const city = selectedCity || profile?.city || 'Bengaluru'

  useEffect(() => {
    const load = async () => {
      if (!profile) {
        setLoading(false)
        setOrderLoading(false)
        return
      }
      try {
        const restaurantResult = await restaurantService.search({
          city: profile.city,
          diet: profile.diet,
          max_price: profile.budget,
          allergens: profile.allergens,
        })
        setRestaurants(restaurantResult.restaurants)
      } catch (error) {
        toast.error(getErrorMessage(error, 'Could not load restaurant recommendations.'))
      } finally {
        setLoading(false)
      }
      try {
        const orderResult = await orderService.list()
        setOrders(orderResult.orders.slice(0, 3))
      } catch (error) {
        toast.error(getErrorMessage(error, 'Could not load recent orders.'))
      } finally {
        setOrderLoading(false)
      }
    }
    void load()
  }, [profile])

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault()
    navigate(`/restaurants?search=${encodeURIComponent(search.trim())}&city=${encodeURIComponent(city)}`)
  }

  const topRated = [...restaurants].sort((first, second) => second.rating - first.rating).slice(0, 4)
  const quickest = [...restaurants]
    .filter(restaurant => typeof restaurant.delivery_time_minutes === 'number')
    .sort((first, second) => (first.delivery_time_minutes || 0) - (second.delivery_time_minutes || 0))
    .slice(0, 4)

  return (
    <div className="dashboard">
      <section className="welcome-banner">
        <div>
          <span className="eyebrow">Today’s table</span>
          <h1>Good evening, {profile?.name?.split(' ')[0] || 'friend'}.</h1>
          <div className="profile-pills">
            <span><MapPin size={14} />{profile?.city}</span><span>{profile?.diet}</span><span>Budget ₹{profile?.budget}</span>
          </div>
        </div>
        <Link className="assistant-shortcut" to="/assistant"><Bot size={22} /><div><small>Ask Twiggy</small><strong>AI food concierge</strong></div><ArrowRight size={18} /></Link>
      </section>
      <form className="search-bar" onSubmit={submitSearch}>
        <label className="location-select"><MapPin size={17} /><select aria-label="Delivery city" value={city} onChange={event => setSelectedCity(event.target.value)}><option>Bengaluru</option><option>Mumbai</option><option>Delhi</option><option>Hyderabad</option><option>Pune</option><option>Chennai</option></select></label>
        <Search size={20} />
        <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search restaurants, dishes or a craving…" aria-label="Search restaurants or dishes" />
        <button className="primary-button">Discover</button>
      </form>
      <section className="dashboard-cuisines">
        <div className="section-heading"><div><span className="eyebrow">A little inspiration</span><h2>What sounds good?</h2></div><Link to="/restaurants">Explore all <ArrowRight size={16} /></Link></div>
        <div className="cuisine-explore">{[
          { name: 'South Indian', symbol: 'DOSA' },
          { name: 'Chinese', symbol: 'WOK' },
          { name: 'Biryani', symbol: 'RICE' },
          { name: 'Street Food', symbol: 'CHAAT' },
        ].map(item => (
          <Link to={`/restaurants?cuisine=${encodeURIComponent(item.name)}&city=${encodeURIComponent(profile?.city || 'Bengaluru')}`} key={item.name}>
            <span>{item.symbol}</span><strong>{item.name}</strong><ArrowRight size={16} />
          </Link>
        ))}</div>
      </section>
      <section className="dashboard-recommendations">
        <div className="section-heading"><div><span className="eyebrow"><Sparkles size={13} /> Chosen for you</span><h2>Restaurants worth a taste</h2></div><Link to="/restaurants">View all <ArrowRight size={16} /></Link></div>
        {loading ? <div className="loading-grid">{[1,2,3].map(n => <div className="skeleton-card" key={n} />)}</div> :
          restaurants.length ? <div className="restaurant-grid">{restaurants.slice(0, 4).map((restaurant, index) => <RestaurantCard restaurant={restaurant} index={index} key={restaurant.id} />)}</div> :
          <div className="empty-state inline"><h3>No matches found</h3><p>Try adjusting your budget or dietary preferences.</p></div>}
      </section>
      {!loading && topRated.length > 0 && <section className="dashboard-secondary-section">
        <div className="section-heading"><div><span className="eyebrow"><Star size={13} /> Top rated</span><h2>Loved by food explorers</h2></div></div>
        <div className="restaurant-grid">{topRated.map((restaurant, index) => <RestaurantCard restaurant={restaurant} index={index + 1} key={restaurant.id} />)}</div>
      </section>}
      {!loading && quickest.length > 0 && <section className="dashboard-secondary-section">
        <div className="section-heading"><div><span className="eyebrow"><Clock3 size={13} /> Quick delivery</span><h2>Good food, on its way</h2></div></div>
        <div className="restaurant-grid">{quickest.map((restaurant, index) => <RestaurantCard restaurant={restaurant} index={index + 2} key={restaurant.id} />)}</div>
      </section>}
      <div className="dashboard-bottom">
        <section>
          <div className="section-heading"><div><span className="eyebrow">Your journey</span><h2>Recent orders</h2></div><Link to="/orders">View all</Link></div>
          {orderLoading ? <div className="skeleton-card order-skeleton" /> : orders.length ? <div className="order-list">{orders.map(order => <Link className="order-row" to={`/orders/${order.order_number}`} key={order.order_number}><div><strong>{order.order_number}</strong><small>{order.status}</small></div><b>₹{order.total}</b></Link>)}</div> :
            <div className="empty-state inline"><h3>No recent orders</h3><p>Your first order will appear here.</p></div>}
        </section>
        <aside className="cuisine-card">
          <span className="eyebrow">Popular tonight</span><h2>Explore a cuisine</h2>
          <div className="cuisine-list">{['South Indian','Chinese','Biryani','Street Food'].map((cuisine, index) => <button key={cuisine} onClick={() => navigate(`/restaurants?cuisine=${encodeURIComponent(cuisine)}&city=${encodeURIComponent(profile?.city || 'Bengaluru')}`)}><span>0{index + 1}</span>{cuisine}<ArrowRight size={15} /></button>)}</div>
        </aside>
      </div>
    </div>
  )
}

function RestaurantCard({ restaurant, index }: { restaurant: Restaurant; index: number }) {
  const photos = [
    'https://images.unsplash.com/photo-1589301760014-d929f3979dbc',
    'https://images.unsplash.com/photo-1567337710282-00832b415979',
    'https://images.unsplash.com/photo-1603894584373-5ac82b2ae398',
    'https://images.unsplash.com/photo-1565557623262-b51c2513a641',
  ]
  return (
    <Link className="restaurant-card" to={`/restaurants/${restaurant.id}`}>
      <div className="restaurant-photo">
        <img src={restaurant.image_url || `${photos[index % photos.length]}?auto=format&fit=crop&w=700&q=85`} alt="" loading="lazy" />
        <span>{restaurant.is_open ? 'Open' : 'Closed'}</span>
      </div>
      <div className="restaurant-card-body"><small>{restaurant.cuisine} · {restaurant.price_band ? '₹'.repeat(restaurant.price_band) : ''}</small><h3>{restaurant.name}</h3><p>{restaurant.description}</p><div><b>★ {restaurant.rating}</b><span>{typeof restaurant.delivery_time_minutes === 'number' ? <><Clock3 size={13} /> {restaurant.delivery_time_source === 'city_center_estimate' ? '~' : ''}{restaurant.delivery_time_minutes} min{restaurant.delivery_time_source === 'city_center_estimate' ? ' est.' : ''}</> : 'ETA unavailable'}</span></div></div>
    </Link>
  )
}
