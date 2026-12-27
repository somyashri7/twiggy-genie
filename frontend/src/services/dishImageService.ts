export interface DishImageRequest {
  id: string
  name: string
  description?: string
  image_url?: string | null
}

const endpoint = import.meta.env.VITE_DISH_IMAGE_ENDPOINT as string | undefined
const memoryCache = new Map<string, string | null>()
const pendingRequests = new Map<string, Promise<string | null>>()

function cacheKey(dish: DishImageRequest) {
  return `twiggy_dish_image:${dish.id}:${dish.name}:${dish.description || ''}`
}

function readCache(key: string) {
  const inMemory = memoryCache.get(key)
  if (inMemory !== undefined) return inMemory
  try {
    const saved = localStorage.getItem(key)
    if (saved) {
      memoryCache.set(key, saved)
      return saved
    }
  } catch {
    // The in-memory cache remains available when browser storage is disabled.
  }
  return undefined
}

function writeCache(key: string, imageUrl: string | null) {
  memoryCache.set(key, imageUrl)
  if (!imageUrl) return
  try {
    localStorage.setItem(key, imageUrl)
  } catch {
    // Image lookup still works for this page when browser storage is disabled.
  }
}

export function findDishImage(dish: DishImageRequest): Promise<string | null> {
  if (dish.image_url) return Promise.resolve(dish.image_url)
  if (!endpoint) return Promise.resolve(null)

  const key = cacheKey(dish)
  const cached = readCache(key)
  if (cached !== undefined) return Promise.resolve(cached)
  const existingRequest = pendingRequests.get(key)
  if (existingRequest) return existingRequest

  const request = (async () => {
    try {
      const url = new URL(endpoint, window.location.origin)
      url.searchParams.set('name', dish.name)
      if (dish.description) url.searchParams.set('description', dish.description)
      const response = await fetch(url)
      if (!response.ok) throw new Error(`Dish image provider returned ${response.status}`)
      const result: unknown = await response.json()
      const imageUrl = result && typeof result === 'object' && 'url' in result
        ? result.url
        : undefined
      if (typeof imageUrl !== 'string' || !/^https?:\/\//i.test(imageUrl)) {
        throw new Error('Dish image provider must return an absolute HTTP(S) url')
      }
      writeCache(key, imageUrl)
      return imageUrl
    } catch (error) {
      console.warn('Dish image lookup failed; showing the built-in fallback.', error)
      writeCache(key, null)
      return null
    } finally {
      pendingRequests.delete(key)
    }
  })()

  pendingRequests.set(key, request)
  return request
}
