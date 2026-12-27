import type { Restaurant } from '../../types'
import RestaurantCard from './RestaurantCard'

interface Props {
  restaurants: Restaurant[]
  onViewMenu: (restaurant: Restaurant) => void
  loadingRestaurantId?: string
}

export default function RestaurantResults({ restaurants, onViewMenu, loadingRestaurantId }: Props) {
  if (!restaurants.length) return <div className="assistant-results-empty">No matching restaurants were returned for this search.</div>
  return (
    <div className="assistant-results-grid restaurant-results">
      {restaurants.map(restaurant => (
        <RestaurantCard
          key={restaurant.id}
          restaurant={restaurant}
          onViewMenu={onViewMenu}
          loading={loadingRestaurantId === restaurant.id}
        />
      ))}
    </div>
  )
}
