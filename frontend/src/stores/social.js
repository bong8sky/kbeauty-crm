import { defineStore } from 'pinia'
import { ref } from 'vue'
import socialApi from '@/api/social'

export const useSocialStore = defineStore('social', () => {
  const keywordConfigs            = ref([])
  const collectStatus             = ref({ running: false, message: '대기 중', new: 0 })
  const analyzeStatus             = ref({ running: false, message: '대기 중' })
  const trustSummary              = ref(null)
  const sentimentSummary          = ref(null)
  const extractedKeywords         = ref([])
  const extractedPositiveKeywords = ref([])
  const productSentimentMap       = ref({})
  const insights                  = ref(localStorage.getItem('kbeauty_insights') || null)
  const insightsLoading           = ref(false)
  const error                     = ref('')
  const loading                   = ref(false)

  // ── 키워드 설정 ───────────────────────────────────────
  async function fetchKeywordConfigs() {
    const { data } = await socialApi.get('/keywords/config/')
    keywordConfigs.value = data
  }

  async function addKeyword(keyword) {
    error.value = ''
    const { data } = await socialApi.post('/keywords/config/', { keyword })
    if (data.error) {
      error.value = data.error
      return false
    }
    keywordConfigs.value = [...keywordConfigs.value, data]
    return true
  }

  async function deleteKeyword(id) {
    await socialApi.delete(`/keywords/config/${id}/`)
    keywordConfigs.value = keywordConfigs.value.filter((k) => k.id !== id)
  }

  // ── 수집 ─────────────────────────────────────────────
  async function fetchCollectStatus() {
    const { data } = await socialApi.get('/collect/')
    collectStatus.value = data
    return data
  }

  async function startCollect(maxVideos = 5, maxPages = 3) {
    error.value = ''
    const { data } = await socialApi.post('/collect/', {
      max_videos: maxVideos,
      max_pages: maxPages,
      run_analysis: true,
    })
    if (data.error) {
      error.value = data.error
      return false
    }
    collectStatus.value = { running: true, message: '수집 중...', new: 0 }
    return true
  }

  // ── 분석 ─────────────────────────────────────────────
  async function fetchAnalyzeStatus() {
    const { data } = await socialApi.get('/analyze/')
    analyzeStatus.value = data
    return data
  }

  async function startAnalyze() {
    error.value = ''
    const { data } = await socialApi.post('/analyze/')
    if (data.error) {
      error.value = data.error
      return false
    }
    analyzeStatus.value = { running: true, message: '분석 중...' }
    return true
  }

  // ── 요약 데이터 + 키워드 + 제품별 감성 ──────────────
  async function fetchSummaries() {
    loading.value = true
    try {
      const [trust, sentiment, negKeywords, posKeywords, productMap] = await Promise.all([
        socialApi.get('/trust-summary/'),
        socialApi.get('/sentiment-summary/'),
        // category 필드 포함 — keyword_extractor.py get_top_keywords() 반환값
        socialApi.get('/keywords/', { params: { top_n: 60, sentiment: 'negative' } }),
        socialApi.get('/keywords/', { params: { top_n: 60, sentiment: 'positive' } }),
        // [추가] 제품별 감성 분포 — get_product_sentiment_map() 반환값
        socialApi.get('/keywords/product-sentiment-map/'),
      ])
      trustSummary.value              = trust.data
      sentimentSummary.value          = sentiment.data
      extractedKeywords.value         = negKeywords.data.keywords || []
      extractedPositiveKeywords.value = posKeywords.data.keywords || []
      productSentimentMap.value       = productMap.data || {}
    } finally {
      loading.value = false
    }
  }

  async function fetchInsights() {
    insightsLoading.value = true
    error.value = ''
    try {
      const { data } = await socialApi.get('/insight/')
      if (data.error) {
        error.value = data.error
      } else {
        insights.value = data.insights
        localStorage.setItem('kbeauty_insights', data.insights)
      }
    } catch (e) {
      error.value = 'AI 인사이트 생성 실패'
    } finally {
      insightsLoading.value = false
    }
  }

  // 수집·분석 결과 표시 상태만 비움. "초기화" 버튼(resetData)과
  // 계정 전환 시 전체 초기화(resetState) 양쪽에서 공통으로 쓰는 부분만 모음.
  function _clearAnalysisDisplay() {
    collectStatus.value             = { running: false, message: '대기 중', new: 0 }
    analyzeStatus.value             = { running: false, message: '대기 중' }
    trustSummary.value              = null
    sentimentSummary.value          = null
    extractedKeywords.value         = []
    extractedPositiveKeywords.value = []
    productSentimentMap.value       = {}
    insights.value                  = null
    insightsLoading.value           = false
    error.value                     = ''
    loading.value                   = false
    localStorage.removeItem('kbeauty_insights')
  }

  // 메모리 상의 표시 상태를 모두 비움(서버 데이터는 그대로) — 계정 전환(로그인/로그아웃) 시 사용.
  // SPA라 전체 새로고침 없이 계정이 바뀌므로, Pinia 스토어가 이전 계정의 값을 메모리에
  // 들고 있다가 새 계정 화면에 그대로 보여주는 것을 막기 위함.
  function resetState() {
    keywordConfigs.value = []
    _clearAnalysisDisplay()
  }

  // ── 데이터 초기화(Opinion 페이지의 "초기화" 버튼) ────────
  // 백엔드 /reset/은 ExternalComment(수집·분석 결과)만 삭제하고 키워드 설정은
  // 유지하므로(버튼 안내 문구와 동일), keywordConfigs는 건드리지 않는다.
  async function resetData() {
    await socialApi.delete('/reset/')
    _clearAnalysisDisplay()
  }

  async function refreshAll() {
    await Promise.all([
      fetchKeywordConfigs(),
      fetchCollectStatus(),
      fetchAnalyzeStatus(),
      fetchSummaries(),
    ])
  }

  return {
    keywordConfigs,
    collectStatus,
    analyzeStatus,
    trustSummary,
    sentimentSummary,
    extractedKeywords,
    extractedPositiveKeywords,
    productSentimentMap,
    insights,
    insightsLoading,
    error,
    loading,
    fetchKeywordConfigs,
    addKeyword,
    deleteKeyword,
    fetchCollectStatus,
    startCollect,
    fetchAnalyzeStatus,
    startAnalyze,
    fetchSummaries,
    fetchInsights,
    resetState,
    resetData,
    refreshAll,
  }
})