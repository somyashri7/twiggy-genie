import { ArrowRight, Bot, MapPin, ShieldCheck, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Landing() {
  const { isAuthenticated } = useAuth()
  return (
    <div className="landing">
      <nav className="landing-nav">
        <Link className="brand" to="/"><span className="brand-mark">TG</span><span>Twiggy <em>Genie</em></span></Link>
        <div className="landing-actions">
          {isAuthenticated ? <Link className="primary-button" to="/dashboard">Open dashboard</Link> : <>
            <Link className="text-link" to="/login">Log in</Link>
            <Link className="primary-button" to="/signup">Get started</Link>
          </>}
        </div>
      </nav>
      <section className="hero-section">
        <div className="hero-copy">
          <span className="hero-kicker"><Sparkles size={15} /> Thoughtful food, beautifully chosen</span>
          <h1>Good food.<br />Better decisions.<br /><em>One conversation.</em></h1>
          <p>Tell Twiggy what you love, and let an intelligent food concierge find the right table, dish and flavour for you.</p>
          <Link className="primary-button hero-button" to={isAuthenticated ? '/dashboard' : '/signup'}>
            Start ordering <ArrowRight size={18} />
          </Link>
          <div className="hero-proof"><span>Curated picks</span><b>•</b><span>Diet-aware</span><b>•</b><span>One-tap cart</span></div>
        </div>
        <div className="hero-visual">
          <div className="hero-image" role="img" aria-label="Elegant Indian meal spread" />
          <div className="floating-card">
            <span className="float-icon"><MapPin size={18} /></span>
            <div><small>Dining near</small><strong>Bengaluru</strong></div>
            <span className="status-dot" />
          </div>
        </div>
      </section>
      <section className="feature-strip">
        <article><span>01</span><Bot size={24} /><h3>Ask naturally</h3><p>Find food using taste, budget and dietary preferences.</p></article>
        <article><span>02</span><ShieldCheck size={24} /><h3>Stay protected</h3><p>Allergen and diet restrictions are enforced at checkout.</p></article>
        <article><span>03</span><Sparkles size={24} /><h3>Order confidently</h3><p>Preview every item and confirm before your order is placed.</p></article>
      </section>
      <footer className="landing-footer"><span>Twiggy Genie</span><small>Good food, considered.</small></footer>
    </div>
  )
}
