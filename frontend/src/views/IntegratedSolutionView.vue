<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import CrmLayout from '@/components/CrmLayout.vue'
import { useSocialStore } from '@/stores/social'
import { useCrmStore } from '@/stores/crm'
import socialApi from '@/api/social'
import robotIcon from '@/assets/images/로봇이미지.png'
import { INTEGRATED_SOLUTION_STORAGE_KEY, parseSolutions, loadIntegratedSolutionCache } from '@/utils/integratedSolution'

const social = useSocialStore()
const crm    = useCrmStore()
const route  = useRoute()

const loading         = ref(false)
const loadingMsg      = ref('AI 교차 분석 중...')
const solutionsText   = ref(null)
const customerSummary = ref(null)
const generatedAt     = ref(null)
const error           = ref('')
const selectedIdx     = ref(null)

function saveCache(solutions, summary) {
  try {
    localStorage.setItem(INTEGRATED_SOLUTION_STORAGE_KEY, JSON.stringify({
      solutions,
      customerSummary: summary,
      generatedAt: new Date().toISOString(),
    }))
  } catch (_) {}
}

function loadCache() {
  const cache = loadIntegratedSolutionCache()
  if (!cache) return
  solutionsText.value   = cache.solutions
  customerSummary.value = cache.customerSummary
  generatedAt.value     = cache.generatedAt
}

function clearCache() {
  localStorage.removeItem(INTEGRATED_SOLUTION_STORAGE_KEY)
  solutionsText.value   = null
  customerSummary.value = null
  generatedAt.value     = null
  error.value           = ''
  selectedIdx.value     = null
}

const generatedAtLabel = computed(() => {
  if (!generatedAt.value) return ''
  const d = new Date(generatedAt.value)
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')} 생성`
})

const trustedCount  = computed(() => social.trustSummary?.trusted  ?? 0)
const totalComments = computed(() => social.trustSummary?.total    ?? 0)
const positivePct   = computed(() => social.sentimentSummary?.positive_pct ?? 0)
const negativePct   = computed(() => social.sentimentSummary?.negative_pct ?? 0)
const topNegKws     = computed(() => (social.extractedKeywords         || []).slice(0, 5))
const topPosKws     = computed(() => (social.extractedPositiveKeywords || []).slice(0, 5))

// 솔루션 생성 전에도, CSV 업로드 + RFM 세그먼트가 끝나 있으면 고객 분석 요약을 미리 보여준다
const liveSummary = computed(() => {
  const seg = crm.segment
  if (!seg || !seg.total) return null
  return {
    total     : seg.total,
    segments  : seg.segments  || [],
    skin_dist : seg.skin_dist || [],
    has_ai_rec: !!crm.aiRecommend?.recommendation,
  }
})
const displaySummary = computed(() => customerSummary.value || liveSummary.value)
const isLivePreview  = computed(() => !customerSummary.value && !!liveSummary.value)

const parsedSolutions = computed(() => parseSolutions(solutionsText.value))

const selectedSolution = computed(() =>
  parsedSolutions.value.find((s) => s.idx === selectedIdx.value) || null
)

function selectSolution(idx) {
  selectedIdx.value = idx
}

function backToList() {
  selectedIdx.value = null
}

onMounted(() => {
  loadCache()
  if (!social.trustSummary) social.fetchSummaries()
  if (!customerSummary.value) {
    crm.fetchSegment().catch(() => {})
    crm.fetchAiRecommend().catch(() => {})
  }

  // BI 대시보드 등에서 ?solution=<idx> 로 특정 솔루션 상세로 바로 진입
  const q = route.query.solution
  if (q !== undefined) {
    const idx = Number(q)
    if (parsedSolutions.value.some((s) => s.idx === idx)) {
      selectedIdx.value = idx
    }
  }
})

const SEG_COLOR = {
  vip: '#F5C518', loyal: '#4A9EFF', potential: '#3DDBC9',
  churn_risk: '#FF5267', dormant: '#7A8499',
}

// 재생성 시 기존 데이터를 즉시 지우지 않고, 새 데이터가 도착하면 교체
async function generate() {
  loading.value = true
  error.value   = ''

  const MAX = 3
  for (let attempt = 1; attempt <= MAX; attempt++) {
    loadingMsg.value = attempt === 1
      ? 'AI 교차 분석 중... (30~60초 소요)'
      : `재시도 중... (${attempt}/${MAX})`
    try {
      const { data } = await socialApi.get('/integrated-solution/', { timeout: 120000 })
      if (data.error) {
        error.value = data.error
        break
      }
      solutionsText.value   = data.solutions
      customerSummary.value = data.customer_summary
      generatedAt.value     = new Date().toISOString()
      selectedIdx.value     = null
      saveCache(data.solutions, data.customer_summary)
      break
    } catch (e) {
      if (attempt < MAX) {
        await new Promise(r => setTimeout(r, 2000))
      } else {
        error.value = e.response?.data?.error || 'AI 솔루션 생성 실패 — 잠시 후 다시 시도해주세요.'
      }
    }
  }
  loading.value = false
}
</script>

<template>
  <CrmLayout title="통합 마케팅 솔루션">
    <div class="page-container">

      <!-- 헤더 -->
      <div class="page-head">
        <div>
          <h1>통합 마케팅 솔루션</h1>
          <p class="sub">고객 분석 × 유튜브 여론 → AI 교차 분석 → 실행 가능한 마케팅 인사이트</p>
        </div>
        <div v-if="parsedSolutions.length" class="head-actions">
          <span v-if="generatedAtLabel" class="gen-ts">{{ generatedAtLabel }}</span>
          <button class="btn sm danger" type="button" @click="clearCache">초기화</button>
        </div>
      </div>

      <!-- 플로우 배너 -->
      <div class="flow-bar">
        <div class="flow-node cust"><span>👥</span><b>고객 분석</b><small>RFM · 피부 타입 · AI 추천</small></div>
        <div class="flow-sep">×</div>
        <div class="flow-node opin"><span>💬</span><b>여론 분석</b><small>키워드 · 감성 · 제품 반응</small></div>
        <div class="flow-sep">→</div>
        <div class="flow-node result"><img :src="robotIcon" class="flow-node-icon" alt="로봇" /><b>통합 솔루션</b><small>교차 인사이트 · 액션 도출</small></div>
      </div>

      <!-- 데이터 프리뷰 -->
      <div class="preview-grid">
        <div class="panel">
          <div class="panel-h">
            <h3>👥 고객 분석 요약</h3>
            <span v-if="isLivePreview" class="more">생성 전 미리보기</span>
          </div>
          <div class="panel-b">
            <template v-if="displaySummary">
              <div class="preview-stat">
                <span class="ps-label">전체 고객</span>
                <strong class="ps-val">{{ displaySummary.total.toLocaleString() }}명</strong>
              </div>
              <div v-if="displaySummary.segments?.length" class="seg-list">
                <div v-for="seg in displaySummary.segments" :key="seg.k" class="seg-row">
                  <span class="seg-dot" :style="{ background: SEG_COLOR[seg.k] || '#4A9EFF' }" />
                  <span class="seg-lab">{{ seg.lab }}</span>
                  <div class="seg-bar-wrap">
                    <div class="seg-bar-fill" :style="{ width: (seg.n / (displaySummary.total || 1) * 100) + '%', background: SEG_COLOR[seg.k] || '#4A9EFF' }" />
                  </div>
                  <span class="seg-n">{{ seg.n }}명</span>
                </div>
              </div>
              <div v-if="displaySummary.skin_dist?.length" class="chip-row">
                <span v-for="sk in displaySummary.skin_dist" :key="sk.k" class="chip">{{ sk.lab }} <b>{{ sk.n }}</b></span>
              </div>
              <div v-if="displaySummary.has_ai_rec" class="ai-badge">✦ AI 추천 분석 포함</div>
            </template>
            <template v-else>
              <p class="muted">CSV 업로드 및 RFM 세그먼트 분석 후 고객 데이터를 불러옵니다.</p>
            </template>
          </div>
        </div>

        <div class="panel">
          <div class="panel-h"><h3>💬 여론 분석 요약</h3></div>
          <div class="panel-b">
            <div class="preview-stat">
              <span class="ps-label">신뢰 댓글</span>
              <strong class="ps-val pos">{{ trustedCount.toLocaleString() }}건</strong>
              <span class="ps-sub">/ 전체 {{ totalComments.toLocaleString() }}</span>
            </div>
            <div class="sent-mini">
              <div class="sm-row"><span>긍정</span><div class="sm-bar"><i class="p" :style="{ width: positivePct + '%' }" /></div><span>{{ positivePct }}%</span></div>
              <div class="sm-row"><span>부정</span><div class="sm-bar"><i class="n" :style="{ width: negativePct + '%' }" /></div><span>{{ negativePct }}%</span></div>
            </div>
            <div v-if="topNegKws.length" class="kw-block">
              <div class="kw-label neg">주요 부정</div>
              <div class="chip-row">
                <span v-for="kw in topNegKws" :key="kw.word" class="chip neg">{{ kw.word }} <b>{{ kw.count }}</b></span>
              </div>
            </div>
            <div v-if="topPosKws.length" class="kw-block">
              <div class="kw-label pos">주요 긍정</div>
              <div class="chip-row">
                <span v-for="kw in topPosKws" :key="kw.word" class="chip pos">{{ kw.word }} <b>{{ kw.count }}</b></span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 생성 버튼 -->
      <div class="gen-area">
        <p v-if="error" class="gen-error">⚠ {{ error }}</p>
        <button class="gen-btn" :disabled="loading" type="button" @click="generate">
          <span v-if="loading" class="spin">⏳</span>
          <img v-else :src="robotIcon" class="gen-btn-icon" alt="로봇" />
          {{ loading ? loadingMsg : (parsedSolutions.length ? '재생성' : '통합 마케팅 솔루션 생성') }}
        </button>
      </div>

      <!-- 솔루션 목록 (선택 전) -->
      <div v-if="parsedSolutions.length && !selectedSolution" class="solutions-grid">
        <button
          v-for="sol in parsedSolutions"
          :key="sol.idx"
          class="sol-list-card"
          type="button"
          @click="selectSolution(sol.idx)"
        >
          <div class="slc-top">
            <span class="sol-num">{{ sol.num }}</span>
            <svg viewBox="0 0 16 16" fill="none" class="slc-arrow">
              <path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </div>
          <span v-if="sol.targetSegment" class="slc-segment">{{ sol.targetSegment }}</span>
          <h3 class="slc-title">{{ sol.title }}</h3>
          <p class="slc-preview">{{ sol.insight }}</p>
        </button>
      </div>

      <!-- 솔루션 상세 (선택 후) -->
      <div v-else-if="selectedSolution" class="solutions">
        <button class="back-btn" type="button" @click="backToList">← 목록으로</button>
        <div class="sol-card">
          <div class="sol-head">
            <span class="sol-num">{{ selectedSolution.num }}</span>
            <h2 class="sol-title">{{ selectedSolution.title }}</h2>
            <span v-if="selectedSolution.targetSegment" class="slc-segment">{{ selectedSolution.targetSegment }}</span>
          </div>
          <div class="sol-basis">
            <div class="basis-col cust">
              <div class="basis-label">👥 고객 근거</div>
              <p class="basis-text">{{ selectedSolution.customerBasis }}</p>
            </div>
            <div class="basis-col opin">
              <div class="basis-label">💬 여론 근거</div>
              <p class="basis-text">{{ selectedSolution.opinionBasis }}</p>
            </div>
          </div>
          <div class="sol-insight">
            <span class="insight-badge">🔗 교차 인사이트</span>
            <p>{{ selectedSolution.insight }}</p>
          </div>
          <div class="sol-footer">
            <div class="footer-block action">
              <div class="footer-label">⚡ 제안 액션</div>
              <p>{{ selectedSolution.action }}</p>
            </div>
            <div class="footer-block effect">
              <div class="footer-label">📈 예상 효과</div>
              <p>{{ selectedSolution.effect }}</p>
            </div>
          </div>
        </div>
      </div>

      <!-- 빈 상태 (로딩 중이 아닐 때) -->
      <div v-else-if="!loading" class="empty-state">
        <img :src="robotIcon" class="es-icon" alt="로봇" />
        <p>위 버튼을 눌러 AI 통합 마케팅 솔루션을 생성하세요.</p>
        <p class="es-sub">고객 세분화 × 유튜브 여론 교차 분석 · 약 30~60초 소요</p>
      </div>

      <!-- 로딩 -->
      <div v-else class="loading-state">
        <div class="ls-dots"><span /><span /><span /></div>
        <p>{{ loadingMsg }}</p>
        <p v-if="parsedSolutions.length" class="loading-sub">기존 솔루션은 완료 후 교체됩니다</p>
      </div>

    </div>
  </CrmLayout>
</template>

<style scoped>
/* 헤더 */
.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 0 8px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 16px;
}
.page-head h1 { margin: 0; font-size: 22px; }
.sub { color: var(--text-3); font-size: 12.5px; margin: 4px 0 0; }

.head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
.gen-ts { font-size: 11.5px; color: var(--text-4); }

/* 초기화 버튼 */
.btn.sm.danger {
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 600;
  border-radius: 7px;
  background: rgba(255, 82, 103, 0.12);
  color: #ff7a89;
  border: 1px solid rgba(255, 82, 103, 0.3);
  cursor: pointer;
  transition: background 0.15s;
}
.btn.sm.danger:hover {
  background: rgba(255, 82, 103, 0.24);
}

/* 플로우 배너 */
.flow-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 14px 20px;
  background: var(--surface);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 12px;
}
.flow-node {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 10px;
  border-radius: 10px;
  text-align: center;
}
.flow-node span { font-size: 20px; }
.flow-node-icon { width: 36px; height: 36px; object-fit: contain; }
.flow-node b { font-size: 12.5px; font-weight: 700; }
.flow-node small { font-size: 10.5px; color: var(--text-3); }
.flow-node.cust   { background: rgba(74,158,255,.08);  border: 1px solid rgba(74,158,255,.2); }
.flow-node.opin   { background: rgba(255,82,103,.08);  border: 1px solid rgba(255,82,103,.2); }
.flow-node.result { background: rgba(159,124,255,.10); border: 1px solid rgba(159,124,255,.25); }
.flow-sep { font-size: 18px; color: var(--text-4); flex-shrink: 0; }

/* 프리뷰 */
.preview-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 4px; }
@media (max-width: 860px) { .preview-grid { grid-template-columns: 1fr; } }
.preview-stat { display: flex; align-items: baseline; gap: 8px; margin-bottom: 10px; }
.ps-label { font-size: 12px; color: var(--text-3); }
.ps-val { font-size: 18px; font-weight: 700; }
.ps-val.pos { color: var(--mint); }
.ps-sub { font-size: 11px; color: var(--text-4); }
.seg-list { display: flex; flex-direction: column; gap: 5px; margin-bottom: 10px; }
.seg-row { display: grid; grid-template-columns: 8px 52px 1fr 48px; gap: 8px; align-items: center; }
.seg-dot { width: 8px; height: 8px; border-radius: 50%; }
.seg-lab { font-size: 11.5px; color: var(--text-2); }
.seg-bar-wrap { height: 4px; background: var(--surface-2); border-radius: 2px; overflow: hidden; }
.seg-bar-fill { height: 100%; border-radius: 2px; transition: width .4s; }
.seg-n { font-size: 11px; color: var(--text-3); text-align: right; }
.chip-row { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 8px; }
.chip { padding: 3px 9px; border-radius: 12px; font-size: 11.5px; background: var(--surface-2); border: 1px solid var(--border-2); color: var(--text-2); }
.chip b { color: var(--text-1); margin-left: 3px; font-size: 10px; }
.chip.neg { background: rgba(255,82,103,.1); color: #ff8fa0; border-color: rgba(255,82,103,.2); }
.chip.pos { background: rgba(61,219,201,.08); color: var(--mint); border-color: rgba(61,219,201,.2); }
.kw-block { margin-bottom: 6px; }
.kw-label { font-size: 11px; font-weight: 700; margin-bottom: 4px; }
.kw-label.neg { color: #ff8fa0; }
.kw-label.pos { color: var(--mint); }
.sent-mini { display: flex; flex-direction: column; gap: 7px; margin-bottom: 12px; }
.sm-row { display: grid; grid-template-columns: 30px 1fr 36px; gap: 8px; align-items: center; font-size: 11.5px; color: var(--text-2); }
.sm-bar { height: 5px; background: var(--surface-2); border-radius: 3px; overflow: hidden; }
.sm-bar i { display: block; height: 100%; border-radius: 3px; }
.sm-bar .p { background: var(--mint); }
.sm-bar .n { background: #ff5267; }
.ai-badge { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; color: var(--mint); padding: 3px 8px; border-radius: 6px; background: rgba(61,219,201,.08); border: 1px solid rgba(61,219,201,.2); }
.muted { color: var(--text-4); font-size: 12.5px; }

/* 생성 버튼 */
.gen-area { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 24px 0 16px; }
.gen-btn {
  display: inline-flex; align-items: center; gap: 10px;
  padding: 13px 32px; border-radius: 12px; font-size: 14.5px; font-weight: 700;
  background: linear-gradient(135deg, #9f7cff, #6c5ce7); color: #fff;
  border: none; cursor: pointer; transition: opacity .2s, transform .15s;
}
.gen-btn:hover:not(:disabled) { opacity: .88; transform: translateY(-1px); }
.gen-btn:disabled { opacity: .5; cursor: not-allowed; }
.spin { animation: spin 1s linear infinite; display: inline-block; }
.gen-btn-icon { width: 26px; height: 26px; object-fit: contain; vertical-align: middle; }
@keyframes spin { to { transform: rotate(360deg); } }
.gen-error { font-size: 12.5px; color: #ff7a89; margin: 0; }

/* 솔루션 목록 (선택 전) — 2열 × 2행 정사각형 형태 */
.solutions-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  padding-bottom: 40px;
}
@media (max-width: 640px) {
  .solutions-grid { grid-template-columns: 1fr; }
}
.sol-list-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 18px 20px;
  background: var(--surface);
  border: 2px solid rgba(255,255,255,0.12);
  border-radius: 14px;
  text-align: left;
  cursor: pointer;
  transition: border-color .15s, box-shadow .15s, background .15s;
}
.sol-list-card:hover {
  border-color: var(--violet, #9f7cff);
  box-shadow: 0 2px 16px rgba(0,0,0,.15);
}
.sol-list-card:hover .slc-arrow { color: var(--violet, #9f7cff); transform: translateX(3px); }
.slc-top { display: flex; align-items: center; justify-content: space-between; }
.slc-arrow { width: 16px; height: 16px; color: var(--text-4); transition: transform .15s, color .15s; }
.slc-title { margin: 0; font-size: 14.5px; font-weight: 700; color: var(--text-1); line-height: 1.4; }
.slc-segment {
  align-self: flex-start;
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 10px;
  background: rgba(159,124,255,.15);
  color: var(--violet, #9f7cff);
  border: 1px solid rgba(159,124,255,.3);
}
.slc-preview { margin: 0; font-size: 12.5px; color: var(--text-3); line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }

/* 솔루션 상세 (선택 후) */
.back-btn {
  align-self: flex-start;
  padding: 6px 14px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-2);
  background: var(--surface);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 8px;
  cursor: pointer;
  transition: background .15s;
}
.back-btn:hover { background: var(--surface-2); }

/* 솔루션 카드 */
.solutions { display: flex; flex-direction: column; gap: 16px; padding-bottom: 40px; }

.sol-card {
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 14px;
  overflow: hidden;
  background: var(--surface);
  animation: fadeUp .35s ease both;
}
.sol-card:nth-child(2) { animation-delay: .08s; }
.sol-card:nth-child(3) { animation-delay: .16s; }
@keyframes fadeUp {
  from { opacity: 0; transform: translateY(10px); }
  to   { opacity: 1; transform: translateY(0); }
}

.sol-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 20px;
  border-bottom: 1px solid var(--border);
  background: linear-gradient(90deg, rgba(159,124,255,.1), transparent);
}
.sol-num {
  width: 26px; height: 26px; border-radius: 50%;
  background: var(--violet, #9f7cff); color: #fff;
  font-size: 12px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.sol-title { margin: 0; font-size: 14.5px; font-weight: 700; color: var(--text-1); line-height: 1.4; }

.sol-basis {
  display: grid;
  grid-template-columns: 1fr 1fr;
  border-bottom: 1px solid var(--border);
}
.basis-col {
  padding: 12px 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.basis-col.cust { border-right: 1px solid var(--border); background: rgba(74,158,255,.03); }
.basis-col.opin { background: rgba(255,82,103,.03); }
.basis-label { font-size: 11px; font-weight: 700; letter-spacing: .04em; }
.basis-col.cust .basis-label { color: #4a9eff; }
.basis-col.opin .basis-label { color: #ff8fa0; }
.basis-text { margin: 0; font-size: 12.5px; color: var(--text-2); line-height: 1.6; }

.sol-insight {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 18px;
  background: rgba(159,124,255,.06);
  border-bottom: 1px solid var(--border);
}
.insight-badge {
  flex-shrink: 0;
  font-size: 11px; font-weight: 700;
  padding: 2px 8px; border-radius: 6px;
  background: rgba(159,124,255,.18); color: var(--violet, #9f7cff);
  margin-top: 2px;
}
.sol-insight p { margin: 0; font-size: 13px; color: var(--text-2); line-height: 1.65; }

.sol-footer {
  display: grid;
  grid-template-columns: 1fr 1fr;
}
.footer-block {
  padding: 12px 18px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.footer-block.action { background: rgba(245,165,0,.04); border-right: 1px solid var(--border); }
.footer-block.effect { background: rgba(61,219,201,.04); }
.footer-label { font-size: 11px; font-weight: 700; letter-spacing: .04em; }
.footer-block.action .footer-label { color: #ffa500; }
.footer-block.effect .footer-label { color: var(--mint); }
.footer-block p { margin: 0; font-size: 12.5px; color: var(--text-2); line-height: 1.6; }

/* 빈/로딩 상태 */
.empty-state { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 40px 24px 60px; color: var(--text-3); font-size: 13.5px; }
.es-icon { width: 110px; height: 110px; object-fit: contain; margin-bottom: 4px; }
.es-sub  { font-size: 12px; color: var(--text-4); }
.loading-state { display: flex; flex-direction: column; align-items: center; gap: 16px; padding: 50px 0; color: var(--text-3); font-size: 13px; }
.loading-sub { font-size: 11.5px; color: var(--text-4); margin: -8px 0 0; }
.ls-dots { display: flex; gap: 8px; }
.ls-dots span { width: 8px; height: 8px; border-radius: 50%; background: var(--violet, #9f7cff); animation: bounce 1.2s ease-in-out infinite; }
.ls-dots span:nth-child(2) { animation-delay: .2s; }
.ls-dots span:nth-child(3) { animation-delay: .4s; }
@keyframes bounce {
  0%, 100% { transform: translateY(0); opacity: .5; }
  50%       { transform: translateY(-8px); opacity: 1; }
}
</style>
