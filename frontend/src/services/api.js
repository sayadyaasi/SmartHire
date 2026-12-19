import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api',
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('resumeai_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('resumeai_token')
      localStorage.removeItem('resumeai_user')
      if (!['/login', '/register'].includes(window.location.pathname)) window.location.assign('/login')
    }
    const detail = error.response?.data?.detail
    error.userMessage = Array.isArray(detail) ? detail.map((item) => item.msg).join(', ') : detail || error.message || 'Something went wrong.'
    return Promise.reject(error)
  },
)

export default api
