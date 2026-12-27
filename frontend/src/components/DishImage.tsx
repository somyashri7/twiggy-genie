import { useEffect, useRef, useState } from 'react'
import { Utensils } from 'lucide-react'
import { findDishImage } from '../services/dishImageService'
import type { DishImageRequest } from '../services/dishImageService'

interface Props {
  dish: DishImageRequest
  className: string
  alt?: string
}

export default function DishImage({ dish, className, alt = '' }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const { id, name, description, image_url } = dish
  const dishKey = `${id}:${name}:${description || ''}`
  const [imageState, setImageState] = useState<{ key: string; url: string | null; failed: boolean }>(() => ({
    key: dishKey,
    url: image_url || null,
    failed: false,
  }))
  const imageUrl = imageState.key === dishKey ? imageState.url : image_url || null
  const failed = imageState.key === dishKey && imageState.failed

  useEffect(() => {
    if (image_url || !import.meta.env.VITE_DISH_IMAGE_ENDPOINT) return

    let active = true
    const load = () => {
      void findDishImage({ id, name, description, image_url }).then(url => {
        if (active) setImageState({ key: dishKey, url, failed: false })
      })
    }
    const element = containerRef.current
    if (element && 'IntersectionObserver' in window) {
      const observer = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) {
          observer.disconnect()
          load()
        }
      }, { rootMargin: '160px' })
      observer.observe(element)
      return () => {
        active = false
        observer.disconnect()
      }
    }

    load()
    return () => { active = false }
  }, [id, name, description, image_url, dishKey])

  return (
    <div className={className} ref={containerRef}>
      {imageUrl && !failed
        ? <img src={imageUrl} alt={alt} loading="lazy" onError={() => setImageState(current => current.key === dishKey ? { ...current, failed: true } : current)} />
        : <div className="food-art-placeholder dish-placeholder" role="img" aria-label={`Food image unavailable for ${dish.name}`}>
            <Utensils size={25} />
            <span>Dish photo</span>
          </div>}
    </div>
  )
}
