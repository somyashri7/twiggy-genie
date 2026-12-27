import { createContext, useContext, useEffect, useState } from 'react'
import type { Cart } from '../types'
import { cartService } from '../services/cartService'
import { useAuth } from './AuthContext'

interface CartContextValue {
  cart: Cart
  loading: boolean
  isOpen: boolean
  setIsOpen: (open: boolean) => void
  refreshCart: () => Promise<void>
  addToCart: (dishId: string, quantity?: number) => Promise<void>
  updateQuantity: (dishId: string, quantity: number) => Promise<void>
  removeItem: (dishId: string) => Promise<void>
  clearCart: () => Promise<void>
}

const CartContext = createContext<CartContextValue | null>(null)

export function CartProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth()
  const [cart, setCart] = useState<Cart>({ items: [], total: 0 })
  const [loading, setLoading] = useState(false)
  const [isOpen, setIsOpen] = useState(false)

  const refreshCart = async () => {
    if (!isAuthenticated) return
    setLoading(true)
    try {
      setCart(await cartService.get())
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isAuthenticated) void refreshCart()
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

export function useCart() {
  const context = useContext(CartContext)
  if (!context) throw new Error('useCart must be used within CartProvider')
  return context
}
