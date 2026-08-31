<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CrmLayout from '@/components/CrmLayout.vue'
import ScenarioChart from '@/components/ScenarioChart.vue'
import { useCrmStore } from '@/stores/crm'

const route = useRoute()
const router = useRouter()
const crm = useCrmStore()

const scenarioId = computed(() => Number(route.params.scenarioId))
const dashboard = computed(() => crm.aiScenarioDashboard?.dashboard || {})
const scenario = computed(() => crm.aiScenarioDashboard?.scenario || null)

const chartRefs = ref([])
const activeClusterTab = ref(null)
const clusterPage = ref(1)
const CLUSTER_PAGE_SIZE = 10

async function loadDashboard() {
  if (!scenarioId.value) return
  chartRefs.value = []
  activeClusterTab.value = null
  clusterPage.value = 1
  await crm.fetchAiScenarioDashboard(scenarioId.value)
}

function selectCluster(name) {
  activeClusterTab.value = activeClusterTab.value === name ? null : name
  clusterPage.value = 1
}

const clusterNames = computed(() => Object.keys(dashboard.value?.cluster_members || {}))
const activeClusterMembers = computed(() =>
  activeClusterTab.value ? dashboard.value?.cluster_members?.[activeClusterTab.value] || [] : [],
)
const clusterMemberCols = computed(() => {
  const first = activeClusterMembers.value[0]
  return first ? Object.keys(first) : []
})
const clusterTotalPages = computed(() =>
  Math.max(1, Math.ceil(activeClusterMembers.value.length / CLUSTER_PAGE_SIZE)),
)
const clusterPageMembers = computed(() => {
  const start = (clusterPage.value - 1) * CLUSTER_PAGE_SIZE
  return activeClusterMembers.value.slice(start, start + CLUSTER_PAGE_SIZE)
})

onMounted(loadDashboard)
watch(scenarioId, loadDashboard)

function backToSelect() {
  router.push({ name: 'ai-recommend' })
}

function downloadPng(idx) {
  chartRefs.value[idx]?.downloadPng()
}

// 분석 기법 → 타입 분류
const methodType = computed(() => {
  const m = (scenario.value?.method || '').replace(/[\s·\/\-]/g, '').toLowerCase()
  if (/코호트|cohort|리텐션|retention/.test(m)) return 'cohort'
  // ※ 로지스틱을 선형 회귀보다 먼저 — "로지스틱 회귀"에 "회귀"가 포함되므로 순서 중요
  if (/로지스틱|logistic|이탈예측|이탈방지/.test(m)) return 'prediction'
  if (/회귀|regression|상관|correlation|피어슨|pearson|스피어만|spearman/.test(m)) return 'regression'
  if (/군집|클러스터|cluster|kmeans|k평균/.test(m)) return 'cluster'
  if (/시계열|timeseries|추세|trend|월별|이동평균/.test(m)) return 'timeseries'
  if (/교차|crosstab|카이제곱|chisquare|chi2|피셔|fisher/.test(m)) return 'crosstab'
  if (/t검정|ttest|anova|분산분석|mannwhitney|kruskal|집단비교/.test(m)) return 'comparison'
  return 'frequency'
})

// 독립변수 / 종속변수 구성 정보
const varInfo = computed(() => {
  const cols = scenario.value?.columns || []
  switch (methodType.value) {
    case 'regression':
      return {
        iv: { label: '독립변수 (X)', cols: cols.slice(0, 1), color: 'blue', desc: '설명 변수' },
        dv: { label: '종속변수 (Y)', cols: cols.slice(1) || ['?'], color: 'violet', desc: '예측 대상' },
        rel: '선형 관계 분석',
      }
    case 'prediction': {
      // 백엔드가 정확히 감지한 predictor_col / binary_col 우선 사용
      const chartData = (dashboard.value?.charts || [])[0]
      const predictor = chartData?.predictor_col
      const binary = chartData?.binary_col
      if (predictor && binary) {
        return {
          iv: { label: '독립변수 (X)', cols: [predictor], color: 'blue', desc: '예측자 · 원인' },
          dv: { label: '종속변수 (Y)', cols: [binary], color: 'violet', desc: '예측 대상 · 결과' },
          rel: '로지스틱 회귀 예측',
        }
      }
      // 폴백: 시나리오 컬럼 순서 사용 (마지막 = 종속)
      const ivCols = cols.length >= 2 ? cols.slice(0, -1) : cols
      const dvCols = cols.length >= 2 ? cols.slice(-1) : ['결과 변수']
      return {
        iv: { label: '독립변수 (X)', cols: ivCols, color: 'blue', desc: '예측자 · 원인' },
        dv: { label: '종속변수 (Y)', cols: dvCols, color: 'violet', desc: '예측 대상 · 결과' },
        rel: '로지스틱 회귀 예측',
      }
    }
    case 'comparison':
      return {
        iv: { label: '집단 변수', cols: cols.slice(0, 1), color: 'blue', desc: '그룹 구분' },
        dv: { label: '측정 변수', cols: cols.slice(1), color: 'violet', desc: '평균 비교' },
        rel: '집단 간 차이 검정',
      }
    case 'crosstab':
      return {
        iv: { label: '행 변수', cols: cols.slice(0, 1), color: 'blue', desc: '범주 A' },
        dv: { label: '열 변수', cols: cols.slice(1), color: 'mint', desc: '범주 B' },
        rel: '교차 빈도 분석',
      }
    case 'timeseries':
      return {
        iv: { label: '시간축 (X)', cols: cols.slice(0, 1), color: 'blue', desc: '날짜·기간' },
        dv: { label: '측정값 (Y)', cols: ['건수 / 빈도'], color: 'violet', desc: '추이 관찰' },
        rel: '시계열 추세 분석',
      }
    case 'cluster':
      return {
        iv: { label: '입력 변수', cols: cols, color: 'blue', desc: '군집화 기준' },
        dv: { label: '결과', cols: ['군집 레이블'], color: 'amber', desc: '자동 분류' },
        rel: 'K-means 군집화',
      }
    case 'cohort':
      return {
        iv: { label: '기준 변수', cols: cols, color: 'blue', desc: '코호트 정의' },
        dv: { label: '측정값', cols: ['잔존율 (%)'], color: 'mint', desc: '리텐션 추적' },
        rel: '코호트 리텐션 분석',
      }
    default: // frequency
      return {
        iv: { label: '분석 변수', cols: cols, color: 'blue', desc: '분포 확인' },
        dv: { label: '측정값', cols: ['빈도 / 비율'], color: 'violet', desc: '분포 시각화' },
        rel: '빈도 분석',
      }
  }
})
</script>

<template>
  <CrmLayout title="AI 시나리오 분석">
    <div class="page-container">
    <div class="page-head">
      <div>
        <h1>{{ scenario?.title || '시나리오 분석' }}</h1>
        <p class="sub">{{ crm.aiScenarioDashboard?.upload_name || '-' }}</p>
      </div>
      <button class="btn sm" type="button" @click="backToSelect">시나리오 선택으로 돌아가기</button>
    </div>

    <!-- 로딩: aiScenarioDashboard가 null인 동안 이전 데이터 노출 차단 -->
    <div v-if="!crm.aiScenarioDashboard" class="loading-state">
      <span class="spin-lg" />
      <p>분석 데이터를 불러오는 중…</p>
    </div>

    <div v-else class="content">

      <!-- 분석 구성 카드 -->
      <div v-if="scenario" class="var-panel">
        <div class="var-panel-h">
          <span class="var-panel-title">분석 구성</span>
          <span class="method-chip">{{ scenario.method }}</span>
        </div>
        <div class="var-body">
          <!-- 독립변수 -->
          <div class="var-block" :class="`var-${varInfo.iv.color}`">
            <div class="var-role">{{ varInfo.iv.label }}</div>
            <div class="var-desc">{{ varInfo.iv.desc }}</div>
            <div class="var-cols">
              <span v-for="col in varInfo.iv.cols" :key="col" class="col-chip">{{ col }}</span>
            </div>
          </div>

          <!-- 관계 화살표 -->
          <div class="var-rel">
            <div class="var-arrow-line"></div>
            <div class="var-rel-label">{{ varInfo.rel }}</div>
          </div>

          <!-- 종속변수 -->
          <div class="var-block" :class="`var-${varInfo.dv.color}`">
            <div class="var-role">{{ varInfo.dv.label }}</div>
            <div class="var-desc">{{ varInfo.dv.desc }}</div>
            <div class="var-cols">
              <span v-for="col in varInfo.dv.cols" :key="col" class="col-chip">{{ col }}</span>
            </div>
          </div>
        </div>

        <!-- 목적 -->
        <div class="purpose-row" v-if="scenario.purpose">
          <span class="purpose-icon">목적</span>
          <span class="purpose-text">{{ scenario.purpose }}</span>
        </div>
      </div>

      <!-- 요약 카드 -->
      <div class="cards">
        <div v-for="(c, i) in dashboard.summary_cards || []" :key="i" class="card">
          <div class="k">{{ c.label }}</div>
          <div class="v">{{ c.value }}</div>
        </div>
      </div>

      <!-- 차트 패널 -->
      <div v-for="(chart, idx) in dashboard.charts || []" :key="idx" class="panel">
        <div class="panel-h">
          <h3>{{ chart.title }}</h3>
          <button class="btn sm" type="button" @click="downloadPng(idx)">PNG 다운로드</button>
        </div>
        <ScenarioChart
          :ref="el => { if (el) chartRefs[idx] = el }"
          :chart="chart"
        />
      </div>

      <!-- 군집별 고객 목록 -->
      <div v-if="clusterNames.length" class="panel">
        <div class="panel-h">
          <h3>군집별 고객 목록</h3>
        </div>
        <div class="cluster-tabs">
          <button
            v-for="name in clusterNames"
            :key="name"
            class="cluster-tab"
            :class="{ active: activeClusterTab === name }"
            type="button"
            @click="selectCluster(name)"
          >
            {{ name }} <span class="cluster-tab-count">{{ dashboard.cluster_members[name].length }}</span>
          </button>
        </div>

        <p v-if="!activeClusterTab" class="panel-b muted">군집을 선택하면 고객 목록이 표시됩니다.</p>
        <div v-else class="panel-b cluster-table-wrap">
          <table class="cluster-table">
            <thead>
              <tr>
                <th v-for="col in clusterMemberCols" :key="col">{{ col }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(member, i) in clusterPageMembers" :key="i">
                <td v-for="col in clusterMemberCols" :key="col">{{ member[col] }}</td>
              </tr>
            </tbody>
          </table>
          <div class="cluster-pagination">
            <button
              class="page-btn"
              type="button"
              :disabled="clusterPage <= 1"
              @click="clusterPage--"
            >← 이전</button>
            <span class="page-info">{{ clusterPage }} / {{ clusterTotalPages }} 페이지 · 총 {{ activeClusterMembers.length }}명</span>
            <button
              class="page-btn"
              type="button"
              :disabled="clusterPage >= clusterTotalPages"
              @click="clusterPage++"
            >다음 →</button>
          </div>
        </div>
      </div>

      <!-- AI 핵심 요약 -->
      <div v-if="dashboard.ai_summary" class="ai-summary-card">
        <div class="ai-summary-label">
          <svg viewBox="0 0 16 16" fill="none" class="ai-icon">
            <circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.4"/>
            <path d="M5 8.5l2 2 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          AI 핵심 요약
        </div>
        <p class="ai-summary-text">{{ dashboard.ai_summary }}</p>
      </div>
      <div v-else-if="dashboard.ai_summary === undefined" class="ai-summary-loading">
        <span class="spin-sm" /> AI 요약 생성 중…
      </div>
    </div>
    </div><!-- /page-container -->
  </CrmLayout>
</template>

<style scoped>
.page-head {
  padding: 18px 0;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.page-head h1 { margin: 0 0 4px; font-size: 20px; font-weight: 700; }
.sub { color: var(--text-3); font-size: 12px; margin: 0; }

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 80px 24px;
  color: var(--text-3);
  font-size: 13px;
}
.spin-lg {
  display: inline-block;
  width: 32px; height: 32px;
  border: 3px solid var(--border-2);
  border-top-color: var(--violet);
  border-radius: 50%;
  animation: spin-lg 0.8s linear infinite;
}
@keyframes spin-lg { to { transform: rotate(360deg); } }


.content { padding: 0 0 40px; display: grid; gap: 16px; }

/* ── 분석 구성 카드 ── */
.var-panel {
  background: var(--surface);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 12px;
  overflow: hidden;
}
.var-panel-h {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--border);
  background: var(--surface-2);
}
.var-panel-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-3);
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.method-chip {
  background: rgba(74,158,255,0.12);
  color: #4A9EFF;
  border: 1px solid rgba(74,158,255,0.3);
  border-radius: 20px;
  padding: 2px 10px;
  font-size: 11px;
  font-weight: 600;
}

.var-body {
  display: flex;
  align-items: center;
  gap: 0;
  padding: 16px;
  flex-wrap: wrap;
  gap: 12px;
}

/* 변수 블록 */
.var-block {
  flex: 1;
  min-width: 140px;
  padding: 14px 16px;
  border-radius: 10px;
  border: 1.5px solid var(--border);
}
.var-blue  { border-color: rgba(74,158,255,0.4);  background: rgba(74,158,255,0.07); }
.var-violet{ border-color: rgba(159,124,255,0.4); background: rgba(159,124,255,0.07); }
.var-mint  { border-color: rgba(61,219,201,0.4);  background: rgba(61,219,201,0.07); }
.var-amber { border-color: rgba(255,157,46,0.4);  background: rgba(255,157,46,0.07); }

.var-role {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.03em;
  margin-bottom: 2px;
}
.var-blue  .var-role { color: #4A9EFF; }
.var-violet .var-role{ color: #9F7CFF; }
.var-mint  .var-role { color: #3DDBC9; }
.var-amber .var-role { color: #FF9D2E; }

.var-desc {
  font-size: 11px;
  color: var(--text-3);
  margin-bottom: 10px;
}
.var-cols { display: flex; flex-wrap: wrap; gap: 6px; }
.col-chip {
  background: var(--surface-2);
  border: 1px solid var(--border-2);
  border-radius: 6px;
  padding: 3px 9px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  font-family: monospace;
}

/* 화살표 */
.var-rel {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 0 8px;
  flex-shrink: 0;
}
.var-arrow-line {
  width: 36px;
  height: 2px;
  background: linear-gradient(90deg, #4A9EFF, #9F7CFF);
  border-radius: 2px;
  position: relative;
}
.var-arrow-line::after {
  content: '';
  position: absolute;
  right: -1px;
  top: -4px;
  border: 5px solid transparent;
  border-left-color: #9F7CFF;
}
.var-rel-label {
  font-size: 10px;
  color: var(--text-3);
  white-space: nowrap;
  text-align: center;
}

/* 목적 */
.purpose-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 16px 14px;
  border-top: 1px solid var(--border);
}
.purpose-icon {
  font-size: 10px;
  font-weight: 700;
  color: var(--text-3);
  background: var(--surface-2);
  border: 1px solid var(--border-2);
  border-radius: 4px;
  padding: 2px 6px;
  white-space: nowrap;
  flex-shrink: 0;
  margin-top: 1px;
}
.purpose-text {
  font-size: 12px;
  color: var(--text-2);
  line-height: 1.6;
}

/* ── 요약 카드 ── */
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 10px;
}
.card {
  background: var(--surface);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 10px;
  padding: 12px;
}
.card .k { font-size: 12px; color: var(--text-3); }
.card .v { margin-top: 6px; font-size: 18px; font-weight: 700; }

/* ── 차트 패널 ── */
.panel {
  background: var(--surface);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 12px;
  overflow: hidden;
}
.panel-h {
  padding: 14px 16px 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.panel-h h3 { margin: 0; font-size: 13px; font-weight: 700; }
.panel-b { padding: 4px 16px 16px; }

.btn.sm {
  padding: 5px 12px;
  border: 1px solid var(--border-2);
  border-radius: 7px;
  font-size: 12px;
  color: var(--text-2);
  background: var(--surface-2);
  cursor: pointer;
}
.btn.sm:hover { border-color: #3A4456; color: #fff; }

/* ── 군집별 고객 목록 ── */
.cluster-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 0 16px 10px;
}
.cluster-tab {
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid var(--border-2);
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
  transition: all 0.15s;
}
.cluster-tab:hover { border-color: var(--text-2); color: var(--text-2); }
.cluster-tab.active {
  background: var(--surface-2);
  border-color: var(--violet);
  color: var(--violet);
}
.cluster-tab-count { opacity: 0.7; }
.cluster-table-wrap { overflow-x: auto; }
.cluster-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}
.cluster-table th, .cluster-table td {
  padding: 7px 12px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  white-space: nowrap;
}
.cluster-table th {
  color: var(--text-3);
  font-weight: 700;
  font-size: 11px;
}
.cluster-pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-top: 12px;
}
.page-btn {
  padding: 5px 12px;
  border: 1px solid var(--border-2);
  border-radius: 7px;
  font-size: 12px;
  color: var(--text-2);
  background: var(--surface-2);
  cursor: pointer;
}
.page-btn:hover:not(:disabled) { border-color: #3A4456; color: #fff; }
.page-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.page-info { font-size: 11.5px; color: var(--text-3); }

/* ── AI 핵심 요약 ── */
.ai-summary-card {
  padding: 16px 18px;
  background: linear-gradient(135deg, rgba(61,219,201,0.10) 0%, rgba(159,124,255,0.12) 100%);
  border: 1.5px solid rgba(61,219,201,0.35);
  border-radius: 12px;
  margin-bottom: 4px;
}
.ai-summary-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: #3DDBC9;
  margin-bottom: 8px;
  text-transform: uppercase;
}
.ai-icon { width: 14px; height: 14px; flex-shrink: 0; }
.ai-summary-text {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-1);
  line-height: 1.65;
}
.ai-summary-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 16px;
  font-size: 13px;
  color: var(--text-3);
  background: var(--surface-2);
  border-radius: 10px;
  margin-bottom: 4px;
}
.spin-sm {
  display: inline-block;
  width: 12px; height: 12px;
  border: 2px solid var(--border-2);
  border-top-color: #3DDBC9;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  flex-shrink: 0;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
