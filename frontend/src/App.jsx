import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/AppLayout.jsx'
import ProtectedRoute from './components/ProtectedRoute.jsx'
import RoleRoute from './components/RoleRoute.jsx'
import { homeForRole, useAuth } from './context/AuthContext.jsx'

const Assistant = lazy(() => import('./pages/Assistant.jsx'))
const CandidatePortal = lazy(() => import('./pages/CandidatePortal.jsx'))
const Candidates = lazy(() => import('./pages/Candidates.jsx'))
const Dashboard = lazy(() => import('./pages/Dashboard.jsx'))
const Jobs = lazy(() => import('./pages/Jobs.jsx'))
const Login = lazy(() => import('./pages/Login.jsx'))
const Register = lazy(() => import('./pages/Register.jsx'))
const ApplicationDetail = lazy(() => import('./pages/ApplicationDetail.jsx'))
const AccountPage = lazy(() => import('./pages/AccountPage.jsx'))

function HomeRedirect() {
  const { user } = useAuth()
  return <Navigate to={homeForRole(user)} replace />
}

function RecruiterCandidates({ mode }) {
  return <RoleRoute role="recruiter"><Candidates mode={mode} /></RoleRoute>
}

export default function App() {
  return (
    <Suspense fallback={<div className="loading-panel">Loading ResumeAI…</div>}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route index element={<HomeRedirect />} />
            <Route path="candidate" element={<RoleRoute role="candidate"><Navigate to="/candidate/dashboard" replace /></RoleRoute>} />
            <Route path="candidate/dashboard" element={<RoleRoute role="candidate"><CandidatePortal view="dashboard" /></RoleRoute>} />
            <Route path="candidate/jobs" element={<RoleRoute role="candidate"><CandidatePortal view="jobs" /></RoleRoute>} />
            <Route path="candidate/applications" element={<RoleRoute role="candidate"><CandidatePortal view="applications" /></RoleRoute>} />
            <Route path="candidate/applications/:applicationId" element={<RoleRoute role="candidate"><ApplicationDetail /></RoleRoute>} />
            <Route path="candidate/resumes" element={<RoleRoute role="candidate"><CandidatePortal view="resumes" /></RoleRoute>} />
            <Route path="candidate/profile" element={<RoleRoute role="candidate"><AccountPage view="profile" /></RoleRoute>} />
            <Route path="candidate/settings" element={<RoleRoute role="candidate"><AccountPage view="settings" /></RoleRoute>} />
            <Route path="dashboard" element={<RoleRoute role="recruiter"><Dashboard /></RoleRoute>} />
            <Route path="jobs" element={<RoleRoute role="recruiter"><Jobs /></RoleRoute>} />
            <Route path="applications" element={<RecruiterCandidates mode="applications" />} />
            <Route path="rankings" element={<RecruiterCandidates mode="rankings" />} />
            <Route path="candidates" element={<Navigate to="/applications" replace />} />
            <Route path="assistant" element={<RoleRoute role="recruiter"><Assistant /></RoleRoute>} />
            <Route path="settings" element={<RoleRoute role="recruiter"><AccountPage view="settings" /></RoleRoute>} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
