import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { authService } from '../services/authService'
import { useAuth } from '../context/AuthContext'
import { getErrorMessage } from '../services/api'

export default function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const { setSession } = useAuth()
  const navigate = useNavigate()

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setLoading(true)
    try {
      const result = await authService.login(email, password)
      await setSession(result.token)
      toast.success('Welcome back')
      navigate('/dashboard')
    } catch (error) {
      toast.error(getErrorMessage(error, 'Could not log in'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <Link className="brand auth-brand" to="/"><span className="brand-mark">TG</span><span>Twiggy <em>Genie</em></span></Link>
      <div className="auth-card">
        <span className="eyebrow">Welcome back</span>
        <h1>Log in to your table</h1>
        <p>Continue your personalised food journey.</p>
        <form onSubmit={submit}>
          <label>Email<input type="email" value={email} onChange={e => setEmail(e.target.value)} required placeholder="you@example.com" /></label>
          <label>Password
            <div className="password-field">
              <input type={showPassword ? 'text' : 'password'} value={password} onChange={e => setPassword(e.target.value)} required placeholder="Your password" />
              <button type="button" onClick={() => setShowPassword(!showPassword)} aria-label="Toggle password visibility">{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button>
            </div>
          </label>
          <button className="primary-button full" disabled={loading}>{loading ? 'Signing in…' : 'Log in'}</button>
        </form>
        <small>New to Twiggy? <Link to="/signup">Create an account</Link></small>
      </div>
    </div>
  )
}
