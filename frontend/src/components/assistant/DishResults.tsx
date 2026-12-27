import { useState } from 'react'
import type { Dish } from '../../types'
import DishCard from './DishCard'

export default function DishResults({ dishes, initialLimit = 5 }: { dishes: Dish[]; initialLimit?: number }) {
  const [showAll, setShowAll] = useState(false)
  if (!dishes.length) return <div className="assistant-results-empty">No dishes were returned for this menu.</div>
  const visibleDishes = showAll ? dishes : dishes.slice(0, initialLimit)
  return (
    <>
      <div className="assistant-results-grid dish-results">{visibleDishes.map(dish => <DishCard key={dish.id} dish={dish} />)}</div>
      {dishes.length > initialLimit && <button className="show-more-results" onClick={() => setShowAll(value => !value)}>
        {showAll ? 'Show fewer dishes' : `Show all ${dishes.length} menu items`}
      </button>}
    </>
  )
}
