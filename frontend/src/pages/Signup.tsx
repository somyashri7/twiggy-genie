import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { authService } from '../services/authService'
import { useAuth } from '../context/AuthContext'
import { getErrorMessage } from '../services/api'
import type { Diet } from '../types'

export default function Signup() {
  const [form, setForm] = useState({ name: '', email: '', password: '', city: 'Bengaluru', address: '', diet: 'veg' as Diet, allergens: [] as string[], budget: 500 })
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const { setSession } = useAuth()
  const navigate = useNavigate()

  const toggleAllergen = (allergen: string) => setForm(current => ({
    ...current,
    allergens: current.allergens.includes(allergen) ? current.allergens.filter(item => item !== allergen) : [...current.allergens, allergen],
  }))

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (form.password.length < 8) {
      toast.error('Password must be at least 8 characters')
      return
    }
    setLoading(true)
    try {
      const result = await authService.signup(form)
      await setSession(result.token)
      toast.success('Your account is ready')
      navigate('/dashboard')
    } catch (error) {
      toast.error(getErrorMessage(error, 'Could not create account'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page signup-page">
      <Link className="brand auth-brand" to="/"><span className="brand-mark">TG</span><span>Twiggy <em>Genie</em></span></Link>
      <div className="auth-card wide">
        <span className="eyebrow">Create your profile</span>
        <h1>Good choices start here</h1>
        <form onSubmit={submit}>
          <div className="form-grid">
            <label>Name<input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} required placeholder="Your name" /></label>
            <label>Email<input type="email" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} required placeholder="you@example.com" /></label>
            <label>Password
              <div className="password-field">
                <input type={showPassword ? 'text' : 'password'} value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} required minLength={8} placeholder="8 characters minimum" />
                <button type="button" onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button>
              </div>
            </label>
            <label>City<select value={form.city} onChange={e => setForm({ ...form, city: e.target.value })}><option>Bengaluru</option><option>Mumbai</option><option>Delhi</option><option>Hyderabad</option><option>Pune</option><option>Chennai</option></select></label>
            <label>Delivery address<input value={form.address} onChange={e => setForm({ ...form, address: e.target.value })} placeholder="Area and street address" /></label>
            <label>Dietary preference<select value={form.diet} onChange={e => setForm({ ...form, diet: e.target.value as Diet })}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label>
            <label>Default budget (₹)<input type="number" min="1" value={form.budget} onChange={e => setForm({ ...form, budget: Number(e.target.value) })} /></label>
          </div>
          <fieldset><legend>Allergens to avoid</legend><div className="chip-group">{['gluten', 'peanut', 'tree_nut', 'dairy', 'soy'].map(allergen => <button type="button" className={form.allergens.includes(allergen) ? 'chip active' : 'chip'} key={allergen} onClick={() => toggleAllergen(allergen)}>{allergen.replace('_', ' ')}</button>)}</div></fieldset>
          <button className="primary-button full" disabled={loading}>{loading ? 'Creating account…' : 'Create account'}</button>
        </form>
        <small>Already a member? <Link to="/login">Log in</Link></small>
      </div>
    </div>
  )
}
