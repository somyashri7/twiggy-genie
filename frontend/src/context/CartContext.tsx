import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import type { Cart } from '../types'
import { cartService } from '../services/cartService'
import { getErrorMessage } from '../services/api'
import { useAuth } from './useAuth'
import { CartContext } from './useCart'

export function CartProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth()
  const [cart, setCart] = useState<Cart>({ items: [], total: 0 })
  const [loading, setLoading] = useState(false)
  const [isOpen, setIsOpen] = useState(false)

  const refreshCart = useCallback(async () => {
    if (!isAuthenticated) return
    setLoading(true)
    try {
      setCart(await cartService.get())
    } finally {
      setLoading(false)
    }
  }, [isAuthenticated])

  useEffect(() => {
    if (!isAuthenticated) return
    let active = true
    cartService.get()
      .then(data => {
        if (active) setCart(data)
      })
      .catch(error => {
        if (active) toast.error(getErrorMessage(error, 'Could not load your cart.'))
      })
    return () => {
      active = false
    }
  }, [isAuthenticated])

  const addToCart = async (dishId: string, quantity = 1) => {
    await cartService.add(dishId, quantity)
    await refreshCart()
  }

  const updateQuantity = async (dishId: string, quantity: number) => {
    if (quantity < 1) {
      await removeItem(dishId)
      return
    }
    await cartService.update(dishId, quantity)
    await refreshCart()
  }

  const removeItem = async (dishId: string) => {
    await cartService.remove(dishId)
    await refreshCart()
  }

  const clearCart = async () => {
    await cartService.clear()
    await refreshCart()
  }

  return (
    <CartContext.Provider value={{ cart, loading, isOpen, setIsOpen, refreshCart, addToCart, updateQuantity, removeItem, clearCart }}>
      {children}
    </CartContext.Provider>
  )
}
