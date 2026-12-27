import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { Bot, Home, ListOrdered, LogOut, ShoppingBag, Store, User } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { useCart } from '../../context/CartContext'
import CartDrawer from '../cart/CartDrawer'

export default function MainLayout() {
  const { profile, logout } = useAuth()
  const { cart, setIsOpen } = useCart()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link className="brand" to="/dashboard">
          <span className="brand-mark">TG</span>
          <span>Twiggy <em>Genie</em></span>
        </Link>
        <nav className="side-nav">
          <NavLink to="/dashboard"><Home size={18} />Dashboard</NavLink>
          <NavLink to="/restaurants"><Store size={18} />Discover</NavLink>
          <NavLink to="/assistant"><Bot size={18} />AI Assistant</NavLink>
          <NavLink to="/orders"><ListOrdered size={18} />Orders</NavLink>
          <NavLink to="/profile"><User size={18} />Profile</NavLink>
        </nav>
        <button className="logout-button" onClick={handleLogout}><LogOut size={17} />Log out</button>
      </aside>

      <main className="app-main">
        <header className="topbar">
          <div>
            <span className="eyebrow">Welcome back</span>
            <strong>{profile?.name || 'Food explorer'}</strong>
          </div>
          <button className="cart-button" onClick={() => setIsOpen(true)}>
            <ShoppingBag size={19} />
            <span>Cart</span>
            {cart.items.length > 0 && <b>{cart.items.reduce((sum, item) => sum + item.quantity, 0)}</b>}
          </button>
        </header>
        <div className="page-content"><Outlet /></div>
      </main>
      <CartDrawer />
    </div>
  )
}
