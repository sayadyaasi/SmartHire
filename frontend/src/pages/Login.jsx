import { useState } from 'react'
import { ArrowRight, ShieldCheck, Sparkles } from 'lucide-react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { homeForRole, useAuth } from '../context/AuthContext.jsx'
import Notice from '../components/Notice.jsx'

export default function Login() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ email: '', password: '' })
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={homeForRole(user)} replace />

  async function submit(event) {
    event.preventDefault()
    setNotice(null)
    setBusy(true)
    try {
      const signedIn = await login(form)
      navigate(homeForRole(signedIn), { replace: true })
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
          <div className="auth-kicker"><Sparkles size={15} /> TALENT, CLEARLY MATCHED</div>
          <h1>Find the right people.<br /><span>Make better decisions.</span></h1>
          <p>One thoughtful workspace for your hiring team and candidates.</p>
          <div className="auth-feature"><ShieldCheck size={18} /><span>Private by design. Your data stays local.</span></div>
        </div>
        <div className="auth-visual-footer">ResumeAI · Local recruitment workspace</div>
      </div>
      <div className="auth-form-side">
        <div className="auth-form-wrap">
          <div className="auth-mobile-title"><span className="brand-mark">R</span> ResumeAI</div>
          <div className="eyebrow">WELCOME BACK</div>
          <h2>Sign in to your workspace</h2>
          <p className="auth-subtitle">Enter your details to continue.</p>
          <Notice notice={notice} />
          <form onSubmit={submit} className="form-stack">
            <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="you@company.com" /></label>
            <label>Password<input type="password" autoComplete="current-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Your password" /></label>
            <button className="button button-primary full-button" disabled={busy}>{busy ? 'Signing in…' : <>Sign in <ArrowRight size={17} /></>}</button>
          </form>
          <p className="auth-switch">New to ResumeAI? <Link to="/register">Create an account</Link></p>
        </div>
      </div>
    </div>
  )
}
