<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { RouterLink } from 'vue-router'
import { Chart, registerables } from 'chart.js'
import { useCrmStore } from '@/stores/crm'
import CrmLayout from '@/components/CrmLayout.vue'
import KpiCard from '@/components/KpiCard.vue'
import { loadIntegratedSolutionCache, parseSolutions, solutionsForSegment } from '@/utils/integratedSolution'

Chart.register(...registerables)

const crm = useCrmStore()

function fmtUploadedAt(val) {
  if (!val) return '-'
  return val.slice(0, 16).replace('T', ' ')
}
const loading = ref(true)
const error = ref(null)

// ── canvas refs (BI charts) ─────────────────────────
const c2 = ref(null)
const c3 = ref(null)
const c4 = ref(null)
const c5 = ref(null)
const c6 = ref(null)

let charts = {}

// ── Dashboard 데이터 ────────────────────────────────
const kpis         = computed(() => crm.dashboard?.kpis     || [])
const primaryKpis  = computed(() => kpis.value.slice(0, 4))
const metaKpis     = computed(() => kpis.value.slice(4))
const channels     = computed(() => crm.dashboard?.channels  || [])
const interests    = computed(() => crm.dashboard?.interests || [])

// RFM 도넛
const CIRCUMFERENCE = 2 * Math.PI * 72
const RFM_COLOR = {
  vip: '#FF9D2E', loyal: '#F5C518', potential: '#4A9EFF',
  churn_risk: '#FF5267', dormant: '#7A8499',
}
const segForDonut   = computed(() => crm.segment?.segments || [])
const segDonutTotal = computed(() => segForDonut.value.reduce((s, v) => s + v.n, 0) || 1)
const donutSegments = computed(() => {
  let cum = 0
  return segForDonut.value.map((s) => {
    const dash = (s.n / segDonutTotal.value) * CIRCUMFERENCE
    const pct  = Math.round((s.n / segDonutTotal.value) * 100)
    const seg  = { ...s, dash, offset: cum, pct }
    cum += dash
    return seg
  })
})

const MARKETING_ACTIONS = {
  vip:        ['전용 할인코드 및 신제품 조기 접근 혜택 발송', '프리미엄 멤버십 초대 및 특별 리워드 제공', '1:1 전담 케어 및 VIP 이벤트 초청'],
  loyal:      ['구매 적립금 2배 이벤트 및 번들 상품 추천', '충성도 프로그램 등급 업그레이드 안내', '맞춤 재구매 쿠폰 및 리워드 캠페인'],
  potential:  ['첫·재구매 혜택 쿠폰 및 베스트셀러 추천', '리마인더 이메일로 구매 전환 유도', '체험단 모집 및 무료 샘플 증정 이벤트'],
  churn_risk: ['이탈 방지 전용 할인 쿠폰 즉시 발송', '재구매 유도 캠페인 및 고객 피드백 요청', '불만 파악을 위한 1:1 상담 연결'],
  dormant:    ['복귀 혜택 및 웰컴백 쿠폰 제공', '신제품·시즌 이벤트 워밍업 이메일', '장기 미방문 사유 조사 후 개선 반영'],
}
// ── 통합 솔루션의 제안 액션을 세그먼트별로 매칭 ──────
const SEG_LABEL = { vip: 'VIP', loyal: '충성', potential: '잠재', churn_risk: '이탈위험', dormant: '휴면' }
const aiSolutions = ref([])

function loadAiSolutions() {
  const cache = loadIntegratedSolutionCache()
  aiSolutions.value = cache?.solutions ? parseSolutions(cache.solutions) : []
}

function aiSolutionsFor(grade) {
  const label = SEG_LABEL[grade]
  if (!label) return []
  return solutionsForSegment(aiSolutions.value, label)
}

function getActions(grade) {
  return MARKETING_ACTIONS[grade] || ['해당 등급의 맞춤 캠페인을 설계하세요.']
}
function isAiAction(grade) { return aiSolutionsFor(grade).length > 0 }
const hasAiSolutions = computed(() => aiSolutions.value.length > 0)

// ── BI 데이터 ───────────────────────────────────────
const d = computed(() => crm.biDashboard)

function pct(v, total) {
  return total ? Math.round((v / total) * 100) : 0
}

const missingWrapStyle = computed(() => {
  const n = (d.value?.missing_rates?.data || []).length || 1
  return { height: `${n * 44 + 60}px` }
})

// ── Chart.js ────────────────────────────────────────
const G = '#222B3B'
const T = '#7A8499'
const COLOR_POSITIVE = '#1D9E75'
const COLOR_RISK     = '#D85A30'

function destroyAll() {
  Object.values(charts).forEach(c => c?.destroy())
  charts = {}
}

function mk(canvas, config) {
  if (!canvas) return null
  const existing = Chart.getChart(canvas)
  if (existing) existing.destroy()
  return new Chart(canvas, config)
}

function formatAxisValue(v) {
  if (v >= 10000) return (v / 10000) + '만'
  if (v >= 1000)  return (v / 1000) + 'K'
  return v
}

function buildCharts() {
  const data = d.value
  if (!data) return


  if (c2.value && data.churn_data?.labels?.length) {
    charts.c2 = mk(c2.value, {
      type: 'bar',
      data: {
        labels: data.churn_data.labels,
        datasets: [
          { label: '유지 고객', data: data.churn_data.retained, backgroundColor: COLOR_POSITIVE, borderColor: COLOR_POSITIVE, borderWidth: 1, stack: 'main', borderRadius: { topLeft: 0, topRight: 0 } },
          { label: '이탈위험',  data: data.churn_data.churn,    backgroundColor: COLOR_RISK,     borderColor: COLOR_RISK,     borderWidth: 1, stack: 'main', borderRadius: { topLeft: 4, topRight: 4 } },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { stacked: true, grid: { display: false }, ticks: { color: T } },
          y: { stacked: true, max: 100, grid: { color: G }, ticks: { color: T, callback: v => v + '%' } },
        },
      },
    })
  }

  if (c3.value && data.numeric_summary?.hist_data?.length) {
    charts.c3 = mk(c3.value, {
      type: 'bar',
      data: {
        labels: data.numeric_summary.hist_labels,
        datasets: [{ label: '고객 수', data: data.numeric_summary.hist_data, backgroundColor: '#7F77DD', borderColor: '#534AB7', borderWidth: 1, borderRadius: 4, borderSkipped: false }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { color: T } },
          y: { grid: { color: G }, ticks: { color: T, callback: formatAxisValue }, beginAtZero: true },
        },
      },
    })
  }

  if (c4.value && data.monthly_signups?.data?.length) {
    charts.c4 = mk(c4.value, {
      type: 'line',
      data: {
        labels: data.monthly_signups.labels,
        datasets: [{ label: '신규 가입', data: data.monthly_signups.data, borderColor: '#4A9EFF', backgroundColor: 'rgba(74,158,255,0.10)', fill: true, tension: 0.3, pointRadius: 3, pointBackgroundColor: '#4A9EFF', pointBorderColor: '#4A9EFF' }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { color: G }, ticks: { color: T, maxTicksLimit: 12 } },
          y: { grid: { color: G }, ticks: { color: T }, beginAtZero: true },
        },
      },
    })
  }

  if (c5.value && data.crosstab?.available && data.crosstab.datasets?.length) {
    charts.c5 = mk(c5.value, {
      type: 'bar',
      data: {
        labels: data.crosstab.labels,
        datasets: data.crosstab.datasets.map((ds, i) => ({
          label: ds.label, data: ds.data, backgroundColor: ds.color, borderColor: ds.color, borderWidth: 1, stack: 'main',
          borderRadius: i === data.crosstab.datasets.length - 1 ? { topLeft: 4, topRight: 4 } : 0,
        })),
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { stacked: true, grid: { display: false }, ticks: { color: T } },
          y: { stacked: true, max: 100, grid: { color: G }, ticks: { color: T, callback: v => v + '%' } },
        },
      },
    })
  }

  if (c6.value && data.missing_rates?.data?.length) {
    const threshold = data.missing_rates.threshold ?? 10
    const missingColors = data.missing_rates.data.map(v => v >= threshold ? COLOR_RISK : COLOR_POSITIVE)
    charts.c6 = mk(c6.value, {
      type: 'bar',
      data: {
        labels: data.missing_rates.labels,
        datasets: [{ data: data.missing_rates.data, backgroundColor: missingColors, borderColor: missingColors, borderWidth: 1, borderRadius: 4 }],
      },
      options: {
        indexAxis: 'y', responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { max: 100, grid: { color: G }, ticks: { color: T, callback: v => v + '%' } },
          y: { grid: { display: false }, ticks: { color: T } },
        },
      },
    })
  }
}

onMounted(async () => {
  loadAiSolutions()
  try {
    await Promise.all([
      crm.fetchDashboard(),
      crm.fetchSegment(),
      crm.fetchBiDashboard(),
    ])
  } catch (e) {
    error.value = e?.message || '데이터 로드 실패'
  } finally {
    loading.value = false
  }
  await nextTick()
  buildCharts()
})

watch(d, async () => {
  await nextTick()
  destroyAll()
  buildCharts()
})

onUnmounted(destroyAll)
</script>

<template>
  <CrmLayout title="대시보드">
    <div v-if="loading" class="state-msg">데이터 로딩 중…</div>
    <div v-else-if="error" class="state-msg">{{ error }}</div>
    <div v-else-if="!crm.dashboard?.has_data && !d?.has_data" class="state-msg">
      CSV를 <RouterLink to="/upload">업로드</RouterLink>하면 분석이 표시됩니다.
    </div>

    <template v-else>
      <div class="page-container">

        <!-- 페이지 헤더 -->
        <div class="page-head">
          <h1>대시보드</h1>
          <p class="sub">{{ crm.dashboard?.brand }} · 업로드 {{ fmtUploadedAt(crm.dashboard?.uploaded_at) }}</p>
        </div>

        <!-- ① 핵심 지표 -->
        <div v-if="primaryKpis.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#E24B4A"></div>
            핵심 지표
          </div>
          <div class="kpi-grid kpi-grid-4">
            <KpiCard
              v-for="(k, i) in primaryKpis" :key="i"
              :label="k.k" :value="k.v" :unit="k.unit" :sub="k.d" :variant="k.cls" tier="primary"
            />
          </div>
          <div v-if="metaKpis.length" class="kpi-grid kpi-meta" :class="`kpi-grid-${metaKpis.length > 3 ? 4 : metaKpis.length}`">
            <KpiCard
              v-for="(k, i) in metaKpis" :key="i + 4"
              :label="k.k" :value="k.v" :unit="k.unit" :sub="k.d" :variant="k.cls" tier="meta"
            />
          </div>
        </div>

        <!-- ② RFM 세그먼트 -->
        <div v-if="donutSegments.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#378ADD"></div>
            RFM 세그먼트
          </div>
          <div class="segment-bar">
            <div class="donut-wrap">
              <svg viewBox="0 0 200 200" class="donut-svg">
                <circle cx="100" cy="100" r="72" fill="none" stroke="var(--surface-2)" stroke-width="28" />
                <circle
                  v-for="s in donutSegments" :key="s.k"
                  cx="100" cy="100" r="72" fill="none"
                  :stroke="s.col || RFM_COLOR[s.k] || '#999'"
                  stroke-width="28"
                  :stroke-dasharray="`${s.dash} ${CIRCUMFERENCE - s.dash}`"
                  :stroke-dashoffset="-s.offset"
                  style="transform-origin:center; transform:rotate(-90deg)"
                />
                <text x="100" y="96" text-anchor="middle" dominant-baseline="middle" class="donut-total-n">
                  {{ segDonutTotal.toLocaleString() }}
                </text>
                <text x="100" y="116" text-anchor="middle" dominant-baseline="middle" class="donut-total-lab">
                  고객
                </text>
              </svg>
              <div class="legend-donut">
                <div v-for="s in donutSegments" :key="s.k" class="leg-row">
                  <span class="leg-dot" :style="{ background: s.col || RFM_COLOR[s.k] }" />
                  <span class="leg-lab">{{ s.lab }}</span>
                  <span class="leg-pct">{{ s.pct }}%</span>
                </div>
              </div>
            </div>
            <div class="action-cards">
              <div v-for="s in donutSegments" :key="s.k" class="action-card">
                <div class="ac-head">
                  <span class="ac-dot" :style="{ background: s.col || RFM_COLOR[s.k] }" />
                  <strong>{{ s.lab }}</strong>
                  <span class="ac-count">{{ s.n.toLocaleString() }}명 · {{ s.pct }}%</span>
                  <span v-if="isAiAction(s.k)" class="ac-ai-badge">AI 제안</span>
                </div>
                <ul v-if="isAiAction(s.k)" class="ac-list ac-list-ai">
                  <li v-for="sol in aiSolutionsFor(s.k)" :key="sol.idx">
                    <RouterLink :to="{ path: '/integrated-solution', query: { solution: sol.idx } }" class="ac-sol-link">
                      {{ sol.title }}
                    </RouterLink>
                  </li>
                </ul>
                <ul v-else-if="hasAiSolutions" class="ac-list">
                  <li v-for="(act, i) in getActions(s.k)" :key="i">{{ act }}</li>
                </ul>
                <p v-else class="ac-empty">
                  <RouterLink to="/integrated-solution" class="ac-sol-link">통합 솔루션 생성</RouterLink> 후 추천 전략이 표시됩니다.
                </p>
              </div>
            </div>
          </div>
        </div>

        <!-- ③ 세부 분포 -->
        <div v-if="channels.length || interests.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#1D9E75"></div>
            세부 분포
          </div>
          <div class="dist-grid">
            <div v-if="channels.length">
              <div class="dist-title">가격대 / 채널 분포</div>
              <div v-for="ch in channels" :key="ch.nm" class="chrow">
                <span class="nm">{{ ch.nm }}</span>
                <div class="bar"><i :style="{ width: ch.rev + '%', background: ch.color }" /></div>
                <span class="v">{{ ch.cnt }}</span>
                <span class="d">{{ ch.rev }}%</span>
              </div>
            </div>
            <div v-if="interests.length">
              <div class="dist-title">관심 카테고리</div>
              <div class="tag-list">
                <span v-for="t in interests" :key="t.nm" class="tag">{{ t.nm }} ({{ t.cnt }})</span>
              </div>
            </div>
          </div>
        </div>

        <!-- ──── BI 분석 섹션 ──────────────────────── -->

        <!-- ④ 데이터 요약 -->
        <div v-if="d" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#888780"></div>
            데이터 요약
          </div>
          <div class="overview-bar">
            <div class="ov-item">
              <span class="ov-label">파일명</span>
              <span class="ov-val file-name">{{ d.csv_overview?.file_name || '-' }}</span>
            </div>
            <div class="ov-item">
              <span class="ov-label">전체 행</span>
              <span class="ov-val">{{ (d.csv_overview?.row_count || 0).toLocaleString() }}행</span>
            </div>
            <div class="ov-item">
              <span class="ov-label">컬럼 수</span>
              <span class="ov-val">{{ d.csv_overview?.col_count || 0 }}개</span>
            </div>
            <div class="ov-item">
              <span class="ov-label">인식된 고객</span>
              <span class="ov-val" :class="d.has_customer_data ? 'val-ok' : 'val-warn'">
                {{ d.has_customer_data ? (d.csv_overview?.customer_count || 0).toLocaleString() + '명' : 'name/email 컬럼 없음' }}
              </span>
            </div>
          </div>
          <div v-if="!d.has_customer_data" class="no-crm-banner" style="margin-top:12px">
            <strong>CRM 분석 컬럼을 인식하지 못했습니다.</strong>
            CSV에 <code>name</code>, <code>email</code> 컬럼이 있어야 고객 데이터가 인식됩니다.
          </div>
        </div>

        <!-- ⑤ 이탈위험 분석 -->
        <div v-if="d?.has_customer_data && d.churn_data?.labels?.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#D85A30"></div>
            세그먼트별 이탈위험 분석
          </div>
          <div class="legend">
            <div class="legend-item"><span class="dot" style="background:#1D9E75"></span><span>유지 고객</span></div>
            <div class="legend-item"><span class="dot" style="background:#D85A30"></span><span>이탈위험</span></div>
          </div>
          <div class="chart-area">
            <canvas ref="c2" role="img" aria-label="세그먼트별 이탈위험 비율 차트"></canvas>
          </div>
        </div>

        <!-- ⑥ 구매 경과일 분포 -->
        <div v-if="d?.has_customer_data && d.numeric_summary?.count > 0" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#1D9E75"></div>
            구매 경과일 분포
          </div>
          <div class="kpi-grid kpi-grid-3" style="margin-bottom:16px">
            <div class="metric-card">
              <span class="mc-label">평균</span>
              <span class="mc-val">{{ d.numeric_summary.mean }}<small>일</small></span>
            </div>
            <div class="metric-card">
              <span class="mc-label">중앙값</span>
              <span class="mc-val">{{ d.numeric_summary.median }}<small>일</small></span>
            </div>
            <div class="metric-card">
              <span class="mc-label">표준편차</span>
              <span class="mc-val">{{ d.numeric_summary.std }}<small>일</small></span>
            </div>
          </div>
          <div class="chart-area">
            <canvas ref="c3" role="img" aria-label="구매 경과일 구간별 고객 수 히스토그램"></canvas>
          </div>
          <p v-if="d.numeric_summary.is_right_skewed" class="insight warn">
            ⚠ 평균({{ d.numeric_summary.mean }}일) > 중앙값({{ d.numeric_summary.median }}일): 우측 꼬리가 긴 분포 — 장기 미구매 고객이 평균을 끌어올리고 있습니다.
          </p>
        </div>

        <!-- ⑦ 월별 신규 가입 -->
        <div v-if="d?.has_customer_data && d.monthly_signups?.data?.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#378ADD"></div>
            월별 신규 가입 추세
          </div>
          <template v-if="d.monthly_signups.data.length > 1">
            <div class="chart-area tall">
              <canvas ref="c4" role="img" aria-label="월별 신규 고객 가입 수 라인 차트"></canvas>
            </div>
          </template>
          <div v-else class="no-trend-msg">
            <span class="no-trend-icon">📅</span>
            <div>
              <strong>{{ d.monthly_signups.labels[0] }} — {{ d.monthly_signups.data[0].toLocaleString() }}명</strong>
              <p>CSV에 <code>joined_date</code> 컬럼이 없어 모든 고객이 업로드 시점으로 등록됐습니다. 가입일 컬럼을 포함한 CSV를 업로드하면 월별 추세를 확인할 수 있습니다.</p>
            </div>
          </div>
        </div>

        <!-- ⑧ 데이터 품질 분석 -->
        <div
          v-if="(d?.has_customer_data && d.crosstab?.available) || d?.missing_rates?.data?.length"
          class="section-card"
        >
          <div class="section-header">
            <div class="section-accent" style="background:#7F77DD"></div>
            데이터 품질 분석
          </div>
          <div class="row-2">
            <div v-if="d.has_customer_data && d.crosstab?.available" class="inner-panel">
              <div class="inner-panel-h">피부타입 × 관심사 교차분석</div>
              <div class="legend">
                <div v-for="ds in d.crosstab.datasets" :key="ds.label" class="legend-item">
                  <span class="dot" :style="{ background: ds.color }"></span>
                  <span>{{ ds.label }}</span>
                </div>
              </div>
              <div class="chart-area">
                <canvas ref="c5" role="img" aria-label="피부타입별 관심사 분포 차트"></canvas>
              </div>
            </div>
            <div v-if="d.missing_rates?.data?.length" class="inner-panel">
              <div class="inner-panel-h">결측치 품질 점검</div>
              <div class="legend">
                <div class="legend-item"><span class="dot" style="background:#D85A30"></span><span>결측 10% 초과</span></div>
                <div class="legend-item"><span class="dot" style="background:#1D9E75"></span><span>정상</span></div>
              </div>
              <div class="chart-area" :style="missingWrapStyle">
                <canvas ref="c6" role="img" aria-label="컬럼별 결측률 가로 막대 차트"></canvas>
              </div>
              <div v-if="d.missing_rates.advice" class="advice-card">{{ d.missing_rates.advice }}</div>
            </div>
          </div>
        </div>

      </div>
    </template>
  </CrmLayout>
</template>

<style scoped>
.page-head { padding: 20px 0 8px; border-bottom: 1px solid var(--border); margin-bottom: 16px; }
.page-head h1 { margin: 0; font-size: 22px; }
.sub { color: var(--text-3); font-size: 12.5px; margin: 4px 0 0; }

/* KPI */
.kpi-meta { margin-top: 8px; }

/* RFM */
.segment-bar { display: grid; grid-template-columns: 200px 1fr; gap: 32px; align-items: start; }
.donut-wrap { display: flex; flex-direction: column; align-items: center; gap: 16px; }
.donut-svg { width: 160px; height: 160px; flex-shrink: 0; }
.donut-total-n { font-size: 18px; font-weight: 700; fill: var(--text); }
.donut-total-lab { font-size: 11px; fill: var(--text-3); }
.legend-donut { display: flex; flex-direction: column; gap: 6px; width: 100%; }
.leg-row { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.leg-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.leg-lab { flex: 1; color: var(--text-2); }
.leg-pct { color: var(--text-3); font-variant-numeric: tabular-nums; }
.action-cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
.action-card { background: var(--surface-2); border-radius: 10px; padding: 14px 16px; }
.ac-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.ac-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.ac-head strong { font-size: 13px; flex: 1; }
.ac-count { font-size: 11px; color: var(--text-3); }
.ac-ai-badge {
  font-size: 10px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 10px;
  background: rgba(159,124,255,.15);
  color: var(--violet, #9f7cff);
  border: 1px solid rgba(159,124,255,.3);
  flex-shrink: 0;
}
.ac-list { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 5px; }
.ac-list li { font-size: 12px; color: var(--text-2); line-height: 1.5; }
.ac-empty { margin: 0; font-size: 12px; color: var(--text-3); line-height: 1.5; }
.ac-sol-link {
  color: var(--violet, #9f7cff);
  font-weight: 600;
  text-decoration: none;
}
.ac-sol-link:hover { text-decoration: underline; }

/* 세부 분포 */
.dist-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
.dist-title { font-size: 12.5px; font-weight: 600; color: var(--text-2); margin-bottom: 12px; }
.chrow { display: grid; grid-template-columns: 120px 1fr 50px 50px; gap: 10px; align-items: center; padding: 8px 0; font-size: 12.5px; }
.chrow .bar { height: 14px; background: var(--surface-2); border-radius: 5px; overflow: hidden; }
.chrow .bar i { display: block; height: 100%; }
.tag-list { display: flex; flex-wrap: wrap; gap: 8px; }
.tag { padding: 6px 10px; background: var(--surface-2); border-radius: 6px; font-size: 12px; }

/* BI panels */
.row-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.inner-panel { background: var(--surface-2); border-radius: 10px; padding: 16px; }
.inner-panel-h { font-size: 12.5px; font-weight: 600; color: var(--text-2); margin-bottom: 12px; }

/* CSV 개요 */
.overview-bar { display: flex; background: var(--surface-2); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
.ov-item { flex: 1; padding: 14px 18px; display: flex; flex-direction: column; gap: 4px; border-right: 1px solid var(--border); }
.ov-item:last-child { border-right: none; }
.ov-label { font-size: 11px; color: var(--text-3); font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; }
.ov-val { font-size: 16px; font-weight: 700; color: var(--text); }
.ov-val.file-name { font-size: 13px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.val-ok { color: #3DDBC9; }
.val-warn { color: #FF9D2E; font-size: 12px; font-weight: 600; }
.no-crm-banner { background: rgba(255,157,46,0.08); border: 1px solid rgba(255,157,46,0.35); border-radius: 10px; padding: 12px 16px; font-size: 13px; color: var(--text-2); line-height: 1.6; }
.no-crm-banner strong { color: #FF9D2E; }
.no-crm-banner code { background: rgba(255,157,46,0.15); border-radius: 4px; padding: 1px 5px; font-size: 12px; color: #FFB78A; }

/* charts */
.chart-area { height: 260px; position: relative; }
.chart-area.tall { height: 300px; }
.doughnut-area { height: 220px; }

.legend { display: flex; flex-wrap: wrap; gap: 8px 14px; padding-bottom: 10px; }
.legend-item { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--text-2); }
.dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.legend-val { color: var(--text-3); margin-left: 2px; }

.metric-card { background: var(--surface-2); border: 1px solid var(--border-2); border-radius: 8px; padding: 12px 14px; display: flex; flex-direction: column; gap: 4px; }
.mc-label { font-size: 13px; color: var(--text-3); }
.mc-val { font-size: 24px; font-weight: 600; color: var(--text); font-variant-numeric: tabular-nums; }
.mc-val small { font-size: 13px; font-weight: 400; color: var(--text-3); margin-left: 2px; }

.insight { font-size: 12px; line-height: 1.5; background: var(--surface-2); border-radius: 6px; padding: 8px 12px; color: var(--text-2); margin-top: 12px; }
.insight.warn { color: #FFB78A; border-left: 3px solid #FF9D2E; }
.advice-card { margin-top: 10px; font-size: 12px; line-height: 1.5; color: var(--text-2); background: var(--surface-2); border-radius: 6px; padding: 8px 12px; border-left: 3px solid #FF9D2E; }

.state-msg { padding: 60px; text-align: center; color: var(--text-3); font-size: 14px; }

.no-trend-msg {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 16px;
  background: var(--surface-2);
  border-radius: 10px;
  border-left: 3px solid var(--border-2);
}
.no-trend-icon { font-size: 24px; flex-shrink: 0; margin-top: 2px; }
.no-trend-msg strong { font-size: 14px; color: var(--text-1); display: block; margin-bottom: 6px; }
.no-trend-msg p { margin: 0; font-size: 12.5px; color: var(--text-3); line-height: 1.6; }
.no-trend-msg code { background: var(--surface); border-radius: 4px; padding: 1px 5px; font-size: 11.5px; color: #4A9EFF; }

@media (max-width: 900px) {
  .segment-bar { grid-template-columns: 1fr; }
  .dist-grid { grid-template-columns: 1fr; }
  .row-2 { grid-template-columns: 1fr; }
}
@media (max-width: 600px) {
  .action-cards { grid-template-columns: 1fr; }
}
</style>
