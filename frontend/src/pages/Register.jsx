import { useState } from 'react'
import { ArrowRight, BriefcaseBusiness, UserRound } from 'lucide-react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { homeForRole, useAuth } from '../context/AuthContext.jsx'
import Notice from '../components/Notice.jsx'

export default function Register() {
  const { user, register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'recruiter' })
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={homeForRole(user)} replace />

  async function submit(event) {
    event.preventDefault()
    setNotice(null)
    setBusy(true)
    try {
      const created = await register(form)
      navigate(homeForRole(created), { replace: true })
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-visual">
        <a className="brand auth-brand" href="/"><span className="brand-mark">R</span><span>Resume<span className="brand-light">AI</span></span></a>
        <div className="auth-visual-content">
          <div className="auth-kicker"><BriefcaseBusiness size={15} /> A BETTER WAY TO HIRE</div>
          <h1>Great work starts<br /><span>with great people.</span></h1>
          <p>Bring job openings, applications, and thoughtful matching together.</p>
          <div className="auth-feature"><UserRound size={18} /><span>One platform, with the right view for every role.</span></div>
        </div>
        <div className="auth-visual-footer">ResumeAI · Local recruitment workspace</div>
      </div>
      <div className="auth-form-side">
        <div className="auth-form-wrap">
          <div className="auth-mobile-title"><span className="brand-mark">R</span> ResumeAI</div>
          <div className="eyebrow">GET STARTED</div>
          <h2>Create your account</h2>
          <p className="auth-subtitle">Choose how you’ll use ResumeAI.</p>
          <Notice notice={notice} />
          <form onSubmit={submit} className="form-stack">
            <div className="role-choice">
              <button type="button" className={form.role === 'recruiter' ? 'role-option selected' : 'role-option'} onClick={() => setForm({ ...form, role: 'recruiter' })}>
                <BriefcaseBusiness size={18} /><span><strong>Recruiter</strong><small>Manage roles &amp; applicants</small></span>
              </button>
              <button type="button" className={form.role === 'candidate' ? 'role-option selected' : 'role-option'} onClick={() => setForm({ ...form, role: 'candidate' })}>
                <UserRound size={18} /><span><strong>Candidate</strong><small>Explore jobs &amp; apply</small></span>
              </button>
            </div>
            <label>Full name<input required minLength="2" maxLength="120" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Your name" autoComplete="name" /></label>
            <label>Email address<input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="you@example.com" autoComplete="email" /></label>
            <label>Password<input required type="password" minLength="8" maxLength="72" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="At least 8 characters" autoComplete="new-password" /></label>
            <button className="button button-primary full-button" disabled={busy}>{busy ? 'Creating account…' : <>Create account <ArrowRight size={17} /></>}</button>
          </form>
          <p className="auth-switch">Already have an account? <Link to="/login">Sign in</Link></p>
        </div>
      </div>
    </div>
  )
}
