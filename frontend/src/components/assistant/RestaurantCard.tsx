import { ArrowUpRight, Clock3, LoaderCircle, MapPin, Star, Utensils } from 'lucide-react'
import type { Restaurant } from '../../types'

interface Props {
  restaurant: Restaurant
  onViewMenu: (restaurant: Restaurant) => void
  loading?: boolean
  disabled?: boolean
}

export default function RestaurantCard({ restaurant, onViewMenu, loading = false, disabled = false }: Props) {
  return (
    <article className="assistant-restaurant-card">
      <div className="assistant-restaurant-image">
        {restaurant.image_url ? (
          <img src={restaurant.image_url} alt="" loading="lazy" />
        ) : (
          <div className="food-art-placeholder restaurant-placeholder"><Utensils size={27} /><span>{restaurant.cuisine}</span></div>
        )}
        <span className={`restaurant-open-pill ${restaurant.is_open ? 'open' : 'closed'}`}>
          <i />{restaurant.is_open ? 'Open now' : 'Closed'}
        </span>
      </div>
      <div className="assistant-restaurant-info">
        <div className="assistant-card-kicker">{restaurant.cuisine}</div>
        <h3>{restaurant.name}</h3>
        {restaurant.description && <p>{restaurant.description}</p>}
        <div className="assistant-restaurant-meta">
          {typeof restaurant.rating === 'number' && <span className="rating"><Star size={14} fill="currentColor" />{restaurant.rating.toFixed(1)}</span>}
          <span><MapPin size={13} />{restaurant.city}</span>
          {typeof restaurant.distance_km === 'number' && <span><MapPin size={13} />{restaurant.distance_km.toFixed(1)} km{restaurant.distance_reference === 'city_center' ? ' from city centre' : ''}</span>}
          {typeof restaurant.delivery_time_minutes === 'number'
            ? <span><Clock3 size={13} />{restaurant.delivery_time_source === 'city_center_estimate' ? '~' : ''}{restaurant.delivery_time_minutes} min{restaurant.delivery_time_source === 'city_center_estimate' ? ' est.' : ''}</span>
            : <span className="muted-meta"><Clock3 size={13} />ETA unavailable</span>}
          {typeof restaurant.price_band === 'number' && restaurant.price_band > 0 && <span className="price-band">{'₹'.repeat(Math.min(restaurant.price_band, 4))}</span>}
        </div>
        <button className="assistant-card-action" disabled={disabled || loading || !restaurant.is_open} aria-busy={loading} onClick={() => onViewMenu(restaurant)}>
          View menu{loading ? <LoaderCircle className="tool-spinner" size={15} /> : <ArrowUpRight size={15} />}
        </button>
      </div>
    </article>
  )
}
