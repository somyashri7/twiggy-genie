import { createContext, useContext } from 'react'
import type { Cart } from '../types'

export interface CartContextValue {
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

export const CartContext = createContext<CartContextValue | null>(null)

export function useCart() {
  const context = useContext(CartContext)
  if (!context) throw new Error('useCart must be used within CartProvider')
  return context
}
