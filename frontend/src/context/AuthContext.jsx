import { createContext, useContext, useMemo, useState } from 'react'
import api from '../services/api.js'

const AuthContext = createContext(null)

export function homeForRole(user) {
  return user?.role === 'candidate' ? '/candidate/dashboard' : '/dashboard'
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('resumeai_user') || 'null')
    } catch {
      return null
    }
  })

  function saveSession(data) {
    localStorage.setItem('resumeai_token', data.access_token)
    localStorage.setItem('resumeai_user', JSON.stringify(data.user))
    setUser(data.user)
  }

  async function login(credentials) {
    const { data } = await api.post('/auth/login', credentials)
    saveSession(data)
    return data.user
  }

  async function register(details) {
    const { data } = await api.post('/auth/register', details)
    saveSession(data)
    return data.user
  }

  async function logout() {
    try {
      if (localStorage.getItem('resumeai_token')) await api.post('/auth/logout')
    } finally {
      localStorage.removeItem('resumeai_token')
      localStorage.removeItem('resumeai_user')
      setUser(null)
    }
  }

  const value = useMemo(() => ({ user, login, register, logout }), [user])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
