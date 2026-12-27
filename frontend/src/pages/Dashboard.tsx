import { ArrowRight, Bot, MapPin, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { restaurantService } from '../services/restaurantService'
import { orderService } from '../services/orderService'
import type { Restaurant, Order } from '../types'

export default function Dashboard() {
  const { profile } = useAuth()
  const navigate = useNavigate()
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')

  useEffect(() => {
    const load = async () => {
      if (!profile) return
      try {
        const [restaurantResult, orderResult] = await Promise.all([
          restaurantService.search({ city: profile.city, diet: profile.diet, max_price: profile.budget, allergens: profile.allergens }),
          orderService.list(),
        ])
        setRestaurants(restaurantResult.restaurants.slice(0, 4))
        setOrders(orderResult.orders.slice(0, 3))
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [profile])

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault()
    navigate(`/restaurants?search=${encodeURIComponent(search)}&city=${encodeURIComponent(profile?.city || 'Bengaluru')}`)
  }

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
        <Search size={20} />
        <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search restaurants or a craving…" />
        <button className="primary-button">Discover</button>
      </form>
      <section>
        <div className="section-heading"><div><span className="eyebrow">Chosen for you</span><h2>Recommended restaurants</h2></div><Link to="/restaurants">View all <ArrowRight size={16} /></Link></div>
        {loading ? <div className="loading-grid">{[1,2,3].map(n => <div className="skeleton-card" key={n} />)}</div> :
          restaurants.length ? <div className="restaurant-grid">{restaurants.map((restaurant, index) => <RestaurantCard restaurant={restaurant} index={index} key={restaurant.id} />)}</div> :
          <div className="empty-state inline"><h3>No matches found</h3><p>Try adjusting your budget or dietary preferences.</p></div>}
      </section>
      <div className="dashboard-bottom">
        <section>
          <div className="section-heading"><div><span className="eyebrow">Your journey</span><h2>Recent orders</h2></div><Link to="/orders">View all</Link></div>
          {orders.length ? <div className="order-list">{orders.map(order => <Link className="order-row" to={`/orders/${order.order_number}`} key={order.order_number}><div><strong>{order.order_number}</strong><small>{order.status}</small></div><b>₹{order.total}</b></Link>)}</div> :
            <div className="empty-state inline"><h3>No recent orders</h3><p>Your first order will appear here.</p></div>}
        </section>
        <aside className="cuisine-card">
          <span className="eyebrow">Popular tonight</span><h2>Explore a cuisine</h2>
          <div className="cuisine-list">{['South Indian','Chinese','Biryani','Street Food'].map((cuisine, index) => <button key={cuisine} onClick={() => navigate(`/restaurants?cuisine=${encodeURIComponent(cuisine)}`)}><span>0{index + 1}</span>{cuisine}<ArrowRight size={15} /></button>)}</div>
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
      <div className="restaurant-photo" style={{ backgroundImage: `url(${photos[index % photos.length]}?auto=format&fit=crop&w=700&q=85)` }}>
        <span>{restaurant.is_open ? 'Open' : 'Closed'}</span>
      </div>
      <div className="restaurant-card-body"><small>{restaurant.cuisine} · {restaurant.price_band ? '₹'.repeat(restaurant.price_band) : ''}</small><h3>{restaurant.name}</h3><div><b>★ {restaurant.rating}</b><span>{restaurant.city}</span></div></div>
    </Link>
  )
}
