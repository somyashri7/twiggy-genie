import { useState } from 'react'
import toast from 'react-hot-toast'
import { useAuth } from '../context/useAuth'
import { profileService } from '../services/profileService'
import type { Diet, Profile as ProfileType } from '../types'

function ProfileForm({ profile, refreshProfile }: { profile: ProfileType | null; refreshProfile: () => Promise<void> }) {
  const [form, setForm] = useState({
    name: profile?.name || '',
    city: profile?.city || 'Bengaluru',
    address: profile?.address || '',
    diet: (profile?.diet || 'veg') as Diet,
    allergens: profile?.allergens || ([] as string[]),
    budget: profile?.budget ?? 500,
  })
  const [saving, setSaving] = useState(false)

  const toggleAllergen = (allergen: string) => setForm(current => ({ ...current, allergens: current.allergens.includes(allergen) ? current.allergens.filter(item => item !== allergen) : [...current.allergens, allergen] }))

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setSaving(true)
    try {
      await profileService.update(form)
      await refreshProfile()
      toast.success('Profile updated')
    } catch (error) {
      toast.error((error as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'Could not update profile')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="profile-card" onSubmit={submit}>
      <div className="profile-avatar">{form.name?.charAt(0).toUpperCase() || 'T'}</div>
      <div className="form-grid">
        <label>Name<input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} required /></label>
        <label>City<select value={form.city} onChange={e => setForm({ ...form, city: e.target.value })}><option>Bengaluru</option><option>Mumbai</option><option>Delhi</option><option>Hyderabad</option><option>Pune</option><option>Chennai</option></select></label>
        <label>Delivery address<input value={form.address} onChange={e => setForm({ ...form, address: e.target.value })} placeholder="Area and street address" /></label>
        <label>Dietary preference<select value={form.diet} onChange={e => setForm({ ...form, diet: e.target.value as Diet })}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label>
        <label>Default budget (₹)<input type="number" min="1" value={form.budget} onChange={e => setForm({ ...form, budget: Number(e.target.value) })} /></label>
      </div>
      <fieldset><legend>Allergens to avoid</legend><div className="chip-group">{['gluten','peanut','tree_nut','dairy','soy'].map(allergen => <button type="button" className={form.allergens.includes(allergen) ? 'chip active' : 'chip'} key={allergen} onClick={() => toggleAllergen(allergen)}>{allergen.replace('_', ' ')}</button>)}</div></fieldset>
      <button className="primary-button" disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</button>
    </form>
  )
}

export default function Profile() {
  const { profile, refreshProfile } = useAuth()
  const formKey = profile ? `${profile.user_id}-${profile.name}-${profile.city}-${profile.diet}-${profile.budget}-${(profile.allergens || []).join(',')}` : 'loading'

  return (
    <div className="profile-page">
      <div className="page-heading"><div><span className="eyebrow">Personal settings</span><h1>Your profile</h1></div></div>
      <ProfileForm key={formKey} profile={profile} refreshProfile={refreshProfile} />
    </div>
  )
}
