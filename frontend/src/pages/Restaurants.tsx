import { useEffect, useState } from 'react'
import { Search, SlidersHorizontal } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { restaurantService } from '../services/restaurantService'
import type { Restaurant, Diet } from '../types'

export default function Restaurants() {
  const { profile } = useAuth()
  const [params, setParams] = useSearchParams()
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState(params.get('search') || '')
  const city = params.get('city') || profile?.city || 'Bengaluru'
  const cuisine = params.get('cuisine') || ''

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      try {
        const result = await restaurantService.search({
          city,
          diet: (params.get('diet') as Diet) || profile?.diet || 'veg',
          max_price: params.get('budget') ? Number(params.get('budget')) : profile?.budget,
          min_rating: params.get('rating') ? Number(params.get('rating')) : undefined,
          allergens: profile?.allergens,
        })
        setRestaurants(result.restaurants)
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [params, profile, city])

  const updateParam = (key: string, value: string) => {
    if (value) params.set(key, value)
    else params.delete(key)
    setParams(params)
  }

  const visible = restaurants.filter(item =>
    (!search || `${item.name} ${item.cuisine}`.toLowerCase().includes(search.toLowerCase())) &&
    (!cuisine || item.cuisine === cuisine)
  )

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">Restaurant discovery</span><h1>Find your next favourite</h1></div></div>
      <div className="discovery-toolbar">
        <label className="toolbar-search"><Search size={18} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search name or cuisine" /></label>
        <label><SlidersHorizontal size={16} /><select value={city} onChange={e => updateParam('city', e.target.value)}><option value="Bengaluru">Bengaluru</option><option value="Mumbai">Mumbai</option><option value="Delhi">Delhi</option><option value="Hyderabad">Hyderabad</option><option value="Pune">Pune</option><option value="Chennai">Chennai</option></select></label>
        <select value={params.get('diet') || profile?.diet || 'veg'} onChange={e => updateParam('diet', e.target.value)}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select>
        <select value={params.get('budget') || ''} onChange={e => updateParam('budget', e.target.value)}><option value="">Any budget</option><option value="300">Under ₹300</option><option value="500">Under ₹500</option><option value="800">Under ₹800</option></select>
        <select value={params.get('rating') || ''} onChange={e => updateParam('rating', e.target.value)}><option value="">Any rating</option><option value="4">4.0+</option><option value="4.5">4.5+</option></select>
      </div>
      {loading ? <div className="loading-grid">{[1,2,3,4].map(n => <div className="skeleton-card" key={n} />)}</div> :
        visible.length ? <div className="restaurant-grid discovery-grid">{visible.map((restaurant, index) => <RestaurantTile restaurant={restaurant} index={index} key={restaurant.id} />)}</div> :
        <div className="empty-state"><h3>No restaurants match</h3><p>Try another city or loosen a filter.</p></div>}
    </div>
  )
}

function RestaurantTile({ restaurant, index }: { restaurant: Restaurant; index: number }) {
  const photos = ['photo-1589301760014-d929f3979dbc','photo-1567337710282-00832b415979','photo-1603894584373-5ac82b2ae398','photo-1565557623262-b51c2513a641','photo-1585937421612-70a008356fbe']
  return (
    <Link className="restaurant-card" to={`/restaurants/${restaurant.id}`}>
      <div className="restaurant-photo" style={{ backgroundImage: `url(https://images.unsplash.com/${photos[index % photos.length]}?auto=format&fit=crop&w=700&q=85)` }}><span>{restaurant.is_open ? 'Open' : 'Closed'}</span></div>
      <div className="restaurant-card-body"><small>{restaurant.cuisine} · {'₹'.repeat(restaurant.price_band)}</small><h3>{restaurant.name}</h3><p>{restaurant.description}</p><div><b>★ {restaurant.rating}</b><span>{restaurant.open_hours}</span></div></div>
    </Link>
  )
}
