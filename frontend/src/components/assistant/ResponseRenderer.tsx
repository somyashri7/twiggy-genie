import type { AgentToolCall } from '../../services/agentService'
import type { Cart, Dish, Order, OrderPreview, Restaurant } from '../../types'
import CartSummary from './CartSummary'
import DishResults from './DishResults'
import OrderPreviewCard from './OrderPreviewCard'
import OrderStatusCard from './OrderStatusCard'
import RestaurantResults from './RestaurantResults'

interface Props {
  tools: AgentToolCall[]
  onViewMenu: (restaurant: Restaurant) => void
  onConfirmOrder: (highValueAcknowledged: boolean) => void
  onShowMoreRestaurants: () => void
  isLoading?: boolean
  loadingRestaurantId?: string
  confirmingOrder?: boolean
}

function record(value: unknown): Record<string, unknown> | null {
  if (typeof value === 'string') {
    try {
      return record(JSON.parse(value) as unknown)
    } catch {
      return null
    }
  }
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null
}

function restaurantsFrom(value: unknown): Restaurant[] {
  const data = record(value)
  if (!data || !Array.isArray(data.restaurants)) return []
  return data.restaurants.filter((item): item is Restaurant => {
    const restaurant = record(item)
    return Boolean(
      restaurant &&
      typeof restaurant.id === 'string' &&
      typeof restaurant.name === 'string' &&
      typeof restaurant.cuisine === 'string' &&
      typeof restaurant.city === 'string',
    )
  }).slice(0, 3)
}

function hasMoreRestaurants(value: unknown): boolean {
  const data = record(value)
  return data?.has_more === true
}

function dishesFrom(value: unknown): Dish[] {
  const data = record(value)
  if (!data || !Array.isArray(data.menu)) return []
  return data.menu.filter((item): item is Dish => {
    const dish = record(item)
    return Boolean(
      dish &&
      typeof dish.id === 'string' &&
      typeof dish.restaurant_id === 'string' &&
      typeof dish.name === 'string' &&
      typeof dish.price === 'number' &&
      ['veg', 'nonveg', 'egg'].includes(String(dish.veg_type)),
    )
  })
}

function menuRestaurantName(value: unknown): string | null {
  const restaurant = record(record(value)?.restaurant)
  return restaurant && typeof restaurant.name === 'string' ? restaurant.name : null
}

function cartFrom(value: unknown): Cart | null {
  const data = record(value)
  if (!data || !Array.isArray(data.items) || typeof data.total !== 'number') return null
  const items = data.items.filter((item): item is Cart['items'][number] => {
    const cartItem = record(item)
    return Boolean(
      cartItem &&
      typeof cartItem.dish_id === 'string' &&
      typeof cartItem.name === 'string' &&
      typeof cartItem.price === 'number' &&
      typeof cartItem.quantity === 'number' &&
      typeof cartItem.subtotal === 'number',
    )
  })
  return { items, total: data.total, restaurant: data.restaurant as Restaurant | undefined }
}

function previewFrom(value: unknown): OrderPreview | null {
  const data = record(value)
  if (
    !data ||
    typeof data.confirmation_id !== 'string' ||
    typeof data.restaurant !== 'string' ||
    typeof data.total !== 'number' ||
    !Array.isArray(data.items)
  ) return null
  return data as unknown as OrderPreview
}

function orderStatusFrom(value: unknown): Order | null {
  const data = record(value)
  if (!data || typeof data.status !== 'string') return null
  return data as unknown as Order
}

export default function ResponseRenderer({
  tools,
  onViewMenu,
  onConfirmOrder,
  onShowMoreRestaurants,
  isLoading = false,
  loadingRestaurantId,
  confirmingOrder = false,
}: Props) {
  if (!Array.isArray(tools) || tools.length === 0) return null
  const isDiscovery = tools.some(tool => tool.name === 'search_restaurants' && tool.status === 'completed')

  return (
    <div className="assistant-response-renderer">
      {tools.map((tool, index) => {
        if (tool.status !== 'completed') return null

        if (tool.name === 'search_restaurants') {
          return <RestaurantResults
            key={`${tool.name}-${index}`}
            restaurants={restaurantsFrom(tool.result)}
            hasMore={hasMoreRestaurants(tool.result)}
            disabled={isLoading}
            onShowMore={onShowMoreRestaurants}
            onViewMenu={onViewMenu}
            loadingRestaurantId={loadingRestaurantId}
          />
        }

        if (tool.name === 'get_menu') {
          const dishes = dishesFrom(tool.result)
          const restaurantName = menuRestaurantName(tool.result)
          return (
            <section className="assistant-menu-results" key={`${tool.name}-${index}`}>
              {restaurantName && <h4>{restaurantName}<span>Menu</span></h4>}
              <DishResults dishes={dishes} initialLimit={isDiscovery ? 2 : dishes.length} />
            </section>
          )
        }

        if (tool.name === 'view_cart') {
          const cart = cartFrom(tool.result)
          return cart ? <CartSummary key={`${tool.name}-${index}`} value={cart} /> : null
        }

        if (tool.name === 'add_to_cart') {
          return <CartSummary key={`${tool.name}-${index}`} />
        }

        if (tool.name === 'preview_order') {
          const preview = previewFrom(tool.result)
          return preview ? <OrderPreviewCard key={`${tool.name}-${index}`} preview={preview} onConfirm={onConfirmOrder} loading={confirmingOrder} /> : null
        }

        if (tool.name === 'place_order' || tool.name === 'track_order' || tool.name === 'cancel_order') {
          const order = orderStatusFrom(tool.result)
          return order ? <OrderStatusCard key={`${tool.name}-${index}`} order={order} /> : null
        }

        return null
      })}
    </div>
  )
}
