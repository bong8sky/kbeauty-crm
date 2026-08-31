import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '@/api/axios'
import { clearAccountScopedCache } from '@/utils/accountScopedStorage'
import { useSocialStore } from '@/stores/social'
import { useCrmStore } from '@/stores/crm'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const loading = ref(false)
  const error = ref('')

  const isLoggedIn = ref(!!localStorage.getItem('access_token'))

  // SPA는 로그인/로그아웃 시 전체 새로고침이 일어나지 않아, Pinia 스토어가 이전 계정의
  // 대시보드·인사이트 데이터를 메모리에 그대로 들고 있을 수 있다. 계정이 바뀌는 모든
  // 지점(로그인/회원가입/로그아웃/토큰 만료)에서 캐시와 스토어 상태를 함께 비운다.
  function resetAppState() {
    clearAccountScopedCache()
    useSocialStore().resetState()
    useCrmStore().resetState()
  }

  async function login(username, password) {
    loading.value = true
    error.value = ''
    try {
      const { data } = await api.post('/auth/login/', { username, password })
      resetAppState()
      localStorage.setItem('access_token', data.access)
      localStorage.setItem('refresh_token', data.refresh)
      user.value = data.user
      isLoggedIn.value = true
      return true
    } catch (e) {
      if (!e.response) {
        error.value =
          'Django 서버(8000)에 연결할 수 없습니다. 다른 터미널에서 python manage.py runserver 를 실행했는지 확인하세요.'
      } else if (e.response.status === 401) {
        error.value =
          e.response.data?.detail || '아이디 또는 비밀번호가 틀렸습니다.'
      } else if (e.response.status === 403) {
        error.value = '접근 거부(403). Django 서버를 재시작한 뒤 다시 로그인하세요.'
      } else {
        error.value = e.response.data?.detail || `로그인 실패 (${e.response.status})`
      }
      return false
    } finally {
      loading.value = false
    }
  }

  async function register(username, email, password, passwordConfirm) {
    loading.value = true
    error.value = ''
    try {
      const { data } = await api.post('/auth/register/', {
        username,
        email,
        password,
        password_confirm: passwordConfirm,
      })
      resetAppState()
      localStorage.setItem('access_token', data.access)
      localStorage.setItem('refresh_token', data.refresh)
      user.value = data.user
      isLoggedIn.value = true
      return { ok: true }
    } catch (e) {
      if (!e.response) {
        error.value = 'Django 서버에 연결할 수 없습니다.'
      } else {
        const errs = e.response.data
        if (typeof errs === 'object') {
          const msgs = Object.values(errs).flat()
          error.value = msgs.join(' ')
        } else {
          error.value = errs?.detail || `회원가입 실패 (${e.response.status})`
        }
      }
      return { ok: false }
    } finally {
      loading.value = false
    }
  }

  async function deleteAccount() {
    loading.value = true
    error.value = ''
    try {
      await api.delete('/auth/delete/')
      logout()
      return { ok: true }
    } catch (e) {
      error.value = e.response?.data?.detail || '계정 삭제 실패'
      return { ok: false }
    } finally {
      loading.value = false
    }
  }

  async function fetchMe() {
    if (!isLoggedIn.value) return
    try {
      const { data } = await api.get('/auth/me/')
      user.value = data
    } catch {
      logout()
    }
  }

  function logout() {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    resetAppState()
    user.value = null
    isLoggedIn.value = false
  }

  return { user, loading, error, isLoggedIn, login, register, deleteAccount, fetchMe, logout }
})
