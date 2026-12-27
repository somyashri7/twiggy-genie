import type { Restaurant } from '../../types'
import RestaurantCard from './RestaurantCard'

interface Props {
  restaurants: Restaurant[]
  hasMore?: boolean
  disabled?: boolean
  onShowMore: () => void
  onViewMenu: (restaurant: Restaurant) => void
  loadingRestaurantId?: string
}

export default function RestaurantResults({ restaurants, hasMore = false, disabled = false, onShowMore, onViewMenu, loadingRestaurantId }: Props) {
  if (!restaurants.length) return <div className="assistant-results-empty">No matching restaurants were returned for this search.</div>
  return (
    <>
      <div className="assistant-results-grid restaurant-results">
        {restaurants.slice(0, 3).map(restaurant => (
          <RestaurantCard
            key={restaurant.id}
            restaurant={restaurant}
            onViewMenu={onViewMenu}
            disabled={disabled}
            loading={loadingRestaurantId === restaurant.id}
          />
        ))}
      </div>
      {hasMore && <button className="show-more-results" disabled={disabled} onClick={onShowMore}>Show more restaurants</button>}
    </>
  )
}
