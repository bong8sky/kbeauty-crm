import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '@/api/axios'
import { clearAccountScopedCache } from '@/utils/accountScopedStorage'

export const useCrmStore = defineStore('crm', () => {
  const dashboard = ref(null)
  const segment = ref(null)
  const customer = ref(null)
  const customers = ref([])
  const opinion = ref(null)
  const aiRecommend = ref(null)
  const aiScenarioDashboard = ref(null)
  const _scenarioDashboardCache = ref({})
  const biDashboard = ref(null)
  const uploadResult = ref(null)
  const loading = ref(false)

  async function fetchDashboard() {
    loading.value = true
    try {
      const { data } = await api.get('/dashboard/')
      dashboard.value = data
    } finally {
      loading.value = false
    }
  }

  async function fetchSegment() {
    const { data } = await api.get('/segments/')
    segment.value = data
  }

  async function fetchCustomer(id) {
    const url = id ? `/customers/${id}/` : '/customers/latest/'
    const { data } = await api.get(url)
    customer.value = data
  }

  async function fetchCustomers() {
    const { data } = await api.get('/customers/')
    customers.value = data
  }

  async function fetchOpinion() {
    const { data } = await api.get('/opinion/')
    opinion.value = data
  }

  async function fetchAiRecommend() {
    const { data } = await api.get('/ai-recommend/')
    aiRecommend.value = data
  }

  async function regenerateAiRecommend() {
    loading.value = true
    try {
      const { data } = await api.post('/ai-recommend/regenerate/')
      aiRecommend.value = data
      clearScenarioDashboardCache()
      return data
    } finally {
      loading.value = false
    }
  }

  async function fetchAiScenarioDashboard(scenarioId) {
    // 세션 내 캐시 히트 → 즉시 반환
    if (_scenarioDashboardCache.value[scenarioId]) {
      aiScenarioDashboard.value = _scenarioDashboardCache.value[scenarioId]
      return aiScenarioDashboard.value
    }
    aiScenarioDashboard.value = null
    const { data } = await api.get(`/ai-recommend/scenarios/${scenarioId}/dashboard/`)
    aiScenarioDashboard.value = data
    _scenarioDashboardCache.value[scenarioId] = data
    return data
  }

  function clearScenarioDashboardCache() {
    _scenarioDashboardCache.value = {}
    aiScenarioDashboard.value = null
  }

  // 계정 전환(로그인/로그아웃) 시 이전 계정의 대시보드·고객 데이터가 메모리에 남아
  // 새 계정 화면에 그대로 보이는 것을 막기 위해 표시 상태를 모두 비움.
  function resetState() {
    dashboard.value = null
    segment.value = null
    customer.value = null
    customers.value = []
    opinion.value = null
    aiRecommend.value = null
    uploadResult.value = null
    loading.value = false
    clearScenarioDashboardCache()
  }

  async function fetchBiDashboard() {
    const { data } = await api.get('/bi/')
    biDashboard.value = data
    return data
  }

  async function uploadCsv(file) {
    loading.value = true
    uploadResult.value = null
    try {
      const form = new FormData()
      form.append('csv_file', file)
      const { data } = await api.post('/uploads/csv/', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      uploadResult.value = data
      // 새 CSV 업로드 시 이전 시나리오·통합 솔루션 캐시 무효화
      clearScenarioDashboardCache()
      aiRecommend.value = null
      clearAccountScopedCache()
      return data
    } finally {
      loading.value = false
    }
  }

  return {
    dashboard,
    segment,
    customer,
    customers,
    opinion,
    aiRecommend,
    aiScenarioDashboard,
    biDashboard,
    uploadResult,
    loading,
    fetchDashboard,
    fetchSegment,
    fetchCustomer,
    fetchCustomers,
    fetchOpinion,
    fetchAiRecommend,
    regenerateAiRecommend,
    fetchAiScenarioDashboard,
    clearScenarioDashboardCache,
    resetState,
    fetchBiDashboard,
    uploadCsv,
  }
})
