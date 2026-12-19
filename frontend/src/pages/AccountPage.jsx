import { CheckCircle2, LockKeyhole, LogOut, MapPin, ShieldCheck, UserRound } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import PageHeader from '../components/PageHeader.jsx'

export default function AccountPage({ view }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const isProfile = view === 'profile'

  async function signOut() {
    await logout()
    navigate('/login', { replace: true })
  }

  return <>
    <PageHeader eyebrow={isProfile ? 'YOUR ACCOUNT' : 'PREFERENCES'} title={isProfile ? 'Profile' : 'Settings'} description={isProfile ? 'Your account details used for applications and workspace access.' : 'Account security and local workspace information.'} />
    {isProfile ? <section className="panel account-panel">
      <div className="account-avatar"><UserRound size={25} /></div>
      <div className="account-fields">
        <div><span>Full name</span><strong>{user?.name}</strong></div>
        <div><span>Email address</span><strong>{user?.email}</strong></div>
        <div><span>Account type</span><strong className="account-role">{user?.role}</strong></div>
      </div>
      <div className="privacy-card"><ShieldCheck size={17} /><div><strong>Profile visibility is restricted</strong><span>Recruiters can only see your details when you submit an application to their job.</span></div></div>
    </section> : <section className="settings-grid">
      <article className="panel settings-card"><div className="settings-icon"><LockKeyhole size={19} /></div><h2>Account security</h2><p>Signed in as <strong>{user?.email}</strong> with the <strong>{user?.role}</strong> role.</p><div className="settings-status"><CheckCircle2 size={15} /> Authenticated session</div><button className="button button-quiet" onClick={signOut}><LogOut size={15} /> Sign out</button></article>
      <article className="panel settings-card"><div className="settings-icon"><MapPin size={19} /></div><h2>Local workspace</h2><p>Your ResumeAI records and uploaded resumes are stored locally on this computer. No AWS integration is active.</p><div className="settings-status"><CheckCircle2 size={15} /> Local SQLite and file storage</div></article>
    </section>}
  </>
}
