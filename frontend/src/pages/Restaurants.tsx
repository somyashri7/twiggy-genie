import { useEffect, useMemo, useState } from 'react'
import { Clock3, Search, SlidersHorizontal, Star } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { useAuth } from '../context/AuthContext'
import { restaurantService } from '../services/restaurantService'
import { getErrorMessage } from '../services/api'
import type { Restaurant, Diet } from '../types'

export default function Restaurants() {
  const { profile } = useAuth()
  const [params, setParams] = useSearchParams()
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [loading, setLoading] = useState(true)
  const city = params.get('city') || profile?.city || 'Bengaluru'
  const profileAllergens = profile?.allergens || []
  const selectedAllergens = useMemo(
    () => [...new Set([...(profile?.allergens || []), ...params.getAll('allergen')])],
    [profile?.allergens, params],
  )
  const dietParam = params.get('diet')
  const diet: Diet = dietParam && ['veg', 'jain', 'eggetarian', 'nonveg'].includes(dietParam)
    ? dietParam as Diet
    : profile?.diet || 'veg'
  const foodTypeParam = params.get('veg_type')
  const vegType = foodTypeParam === 'veg' || foodTypeParam === 'nonveg' || foodTypeParam === 'egg'
    ? foodTypeParam
    : undefined

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      try {
        const result = await restaurantService.search({
          city,
          diet,
          max_price: params.get('budget') ? Number(params.get('budget')) : profile?.budget,
          min_rating: params.get('rating') ? Number(params.get('rating')) : undefined,
          allergens: selectedAllergens,
          cuisine: params.get('cuisine') || undefined,
          search: params.get('search') || undefined,
          max_delivery_time: params.get('delivery_time') ? Number(params.get('delivery_time')) : undefined,
          veg_type: vegType,
        })
        setRestaurants(result.restaurants)
      } catch (error) {
        setRestaurants([])
        toast.error(getErrorMessage(error, 'Could not load restaurants.'))
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [params, profile, city, diet, selectedAllergens, vegType])

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next)
  }

  const submitSearch = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    updateParam('search', String(form.get('search') || '').trim())
  }

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">Restaurant discovery</span><h1>Find your next favourite</h1></div></div>
      <form className="discovery-toolbar" onSubmit={submitSearch}>
        <div className="toolbar-search"><Search size={18} /><input key={params.get('search') || ''} name="search" defaultValue={params.get('search') || ''} placeholder="Search restaurants, dishes or cuisines" aria-label="Search restaurants, dishes or cuisines" /><button className="filter-search-button" type="submit">Search</button></div>
        <label><SlidersHorizontal size={16} /><select value={city} onChange={e => updateParam('city', e.target.value)}><option value="Bengaluru">Bengaluru</option><option value="Mumbai">Mumbai</option><option value="Delhi">Delhi</option><option value="Hyderabad">Hyderabad</option><option value="Pune">Pune</option><option value="Chennai">Chennai</option></select></label>
        <select aria-label="Dietary preference" value={diet} onChange={e => updateParam('diet', e.target.value)}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select>
        <select aria-label="Food type" value={vegType || ''} onChange={e => updateParam('veg_type', e.target.value)}><option value="">All food types</option><option value="veg">Vegetarian dishes</option><option value="egg">Egg dishes</option><option value="nonveg">Non-vegetarian dishes</option></select>
        <select value={params.get('budget') || ''} onChange={e => updateParam('budget', e.target.value)}><option value="">Any budget</option><option value="300">Under ₹300</option><option value="500">Under ₹500</option><option value="800">Under ₹800</option></select>
        <select value={params.get('rating') || ''} onChange={e => updateParam('rating', e.target.value)}><option value="">Any rating</option><option value="4">4.0+</option><option value="4.5">4.5+</option></select>
        <select aria-label="Maximum delivery time" value={params.get('delivery_time') || ''} onChange={e => updateParam('delivery_time', e.target.value)}><option value="">Any delivery time</option><option value="30">Under 30 min</option><option value="45">Under 45 min</option><option value="60">Under 60 min</option></select>
      </form>
      <nav className="cuisine-chips" aria-label="Popular cuisines">
        <button className={!params.get('cuisine') ? 'active' : ''} onClick={() => updateParam('cuisine', '')}>All cuisines</button>
        {['South Indian', 'Chinese', 'Biryani', 'Street Food'].map(cuisine => (
          <button className={params.get('cuisine') === cuisine ? 'active' : ''} key={cuisine} onClick={() => updateParam('cuisine', cuisine)}>{cuisine}</button>
        ))}
      </nav>
      <div className="allergen-filter">
        <span>Avoid allergens</span>
        {['peanut', 'tree_nut', 'dairy', 'gluten', 'soy'].map(allergen => {
          const savedInProfile = profileAllergens.includes(allergen)
          const selected = selectedAllergens.includes(allergen)
          return <button
            type="button"
            className={selected ? 'active' : ''}
            disabled={savedInProfile}
            title={savedInProfile ? 'Saved in your profile preferences' : undefined}
            key={allergen}
            onClick={() => {
              const next = new URLSearchParams(params)
              const current = next.getAll('allergen')
              next.delete('allergen')
              const updated = current.includes(allergen)
                ? current.filter(item => item !== allergen)
                : [...current, allergen]
              updated.forEach(item => next.append('allergen', item))
              setParams(next)
            }}
          >{allergen.replace('_', ' ')}</button>
        })}
      </div>
      {!loading && <div className="results-caption"><span>{restaurants.length} restaurants</span><span><Star size={14} fill="currentColor" /> Real-time matches for your preferences</span></div>}
      {loading ? <div className="loading-grid">{[1,2,3,4].map(n => <div className="skeleton-card" key={n} />)}</div> :
        restaurants.length ? <div className="restaurant-grid discovery-grid">{restaurants.map((restaurant, index) => <RestaurantTile restaurant={restaurant} index={index} key={restaurant.id} />)}</div> :
        <div className="empty-state"><h3>No restaurants match</h3><p>Try another city or loosen a filter.</p></div>}
    </div>
  )
}

function RestaurantTile({ restaurant, index }: { restaurant: Restaurant; index: number }) {
  const photos = ['photo-1589301760014-d929f3979dbc','photo-1567337710282-00832b415979','photo-1603894584373-5ac82b2ae398','photo-1565557623262-b51c2513a641','photo-1585937421612-70a008356fbe']
  return (
    <Link className="restaurant-card" to={`/restaurants/${restaurant.id}`}>
      <div className="restaurant-photo"><img src={`https://images.unsplash.com/${photos[index % photos.length]}?auto=format&fit=crop&w=700&q=85`} alt="" loading="lazy" /><span>{restaurant.is_open ? 'Open' : 'Closed'}</span></div>
      <div className="restaurant-card-body"><small>{restaurant.cuisine} · {'₹'.repeat(restaurant.price_band)}</small><h3>{restaurant.name}</h3><p>{restaurant.description}</p><div><b>★ {restaurant.rating}</b><span className="restaurant-delivery">{typeof restaurant.delivery_time_minutes === 'number' ? <><Clock3 size={13} />{restaurant.delivery_time_source === 'city_center_estimate' ? '~' : ''}{restaurant.delivery_time_minutes} min{restaurant.delivery_time_source === 'city_center_estimate' ? ' est.' : ''}</> : 'ETA unavailable'}</span></div></div>
    </Link>
  )
}
