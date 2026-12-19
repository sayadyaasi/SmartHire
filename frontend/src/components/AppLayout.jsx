import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { BriefcaseBusiness, Bot, ChevronDown, CircleUserRound, FileText, LayoutDashboard, LogOut, SearchCheck, Settings, UserRound, Users } from 'lucide-react'
import { useAuth } from '../context/AuthContext.jsx'

const recruiterLinks = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/jobs', label: 'Job Openings', icon: BriefcaseBusiness },
  { to: '/applications', label: 'Applications', icon: Users },
  { to: '/rankings', label: 'Candidate Rankings', icon: SearchCheck },
  { to: '/assistant', label: 'AI Assistant', icon: Bot },
  { to: '/settings', label: 'Settings', icon: Settings },
]

const candidateLinks = [
  { to: '/candidate/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/candidate/jobs', label: 'Browse Jobs', icon: BriefcaseBusiness },
  { to: '/candidate/applications', label: 'My Applications', icon: Users },
  { to: '/candidate/resumes', label: 'My Resumes', icon: FileText },
  { to: '/candidate/profile', label: 'Profile', icon: UserRound },
  { to: '/candidate/settings', label: 'Settings', icon: Settings },
]

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const links = user?.role === 'candidate' ? candidateLinks : recruiterLinks

  async function signOut() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href={user?.role === 'candidate' ? '/candidate/dashboard' : '/dashboard'}>
          <span className="brand-mark">R</span><span>Resume<span className="brand-light">AI</span></span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="nav-list">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <div className="sidebar-note-icon"><CircleUserRound size={17} /></div>
            <strong>Local &amp; private</strong>
            <span>Your recruitment data stays on this device.</span>
          </div>
          <button className="profile-button" onClick={signOut}>
            <div className="avatar">{user?.name?.slice(0, 1).toUpperCase()}</div>
            <div className="profile-copy"><strong>{user?.name}</strong><span>{user?.role}</span></div>
            <LogOut size={17} />
          </button>
        </div>
      </aside>
      <main className="main-panel">
        <header className="topbar">
          <div className="mobile-brand"><span className="brand-mark">R</span> ResumeAI</div>
          <span className="topbar-context">{user?.role === 'candidate' ? 'Candidate portal' : 'Recruiter workspace'}</span>
          <div className="topbar-user"><span className="status-dot" />Local workspace <ChevronDown size={15} /></div>
        </header>
        <div className="page-content"><Outlet /></div>
      </main>
    </div>
  )
}
