import type { Dish } from '../../types'
import DishCard from './DishCard'

export default function DishResults({ dishes }: { dishes: Dish[] }) {
  if (!dishes.length) return <div className="assistant-results-empty">No dishes were returned for this menu.</div>
  return <div className="assistant-results-grid dish-results">{dishes.map(dish => <DishCard key={dish.id} dish={dish} />)}</div>
}
