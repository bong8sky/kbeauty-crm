import axios from 'axios'
import { clearAccountScopedCache } from '@/utils/accountScopedStorage'
import { API_BASE_URL } from '@/api/config'

const socialApi = axios.create({
  baseURL: `${API_BASE_URL}/api/social`,
  headers: { 'Content-Type': 'application/json' },
})

socialApi.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

socialApi.interceptors.response.use(
  (res) => res,
  async (error) => {
    if (error.response?.status === 401 && !error.config._retry) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      clearAccountScopedCache()
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)

export default socialApi
