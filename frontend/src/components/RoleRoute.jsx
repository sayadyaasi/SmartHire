import { Navigate } from 'react-router-dom'
import { homeForRole, useAuth } from '../context/AuthContext.jsx'

export default function RoleRoute({ role, children }) {
  const { user } = useAuth()
  return user?.role === role ? children : <Navigate to={homeForRole(user)} replace />
}
