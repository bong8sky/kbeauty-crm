<script setup>
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import CrmLayout from '@/components/CrmLayout.vue'
import KpiCard from '@/components/KpiCard.vue'
import { useCrmStore } from '@/stores/crm'

const crm = useCrmStore()

function fmtUploadedAt(val) {
  if (!val) return '-'
  return val.slice(0, 16).replace('T', ' ')
}

onMounted(() => {
  crm.fetchDashboard()
  crm.fetchSegment()
})

const kpis = computed(() => crm.dashboard?.kpis || [])
const primaryKpis = computed(() => kpis.value.slice(0, 4))
const metaKpis = computed(() => kpis.value.slice(4))
const segments = computed(() => crm.dashboard?.segments || [])
const channels = computed(() => crm.dashboard?.channels || [])
const interests = computed(() => crm.dashboard?.interests || [])
const segTotal = computed(() => crm.dashboard?.seg_total || 1)

const CIRCUMFERENCE = 2 * Math.PI * 72
const RFM_COLOR = { vip: '#FF9D2E', loyal: '#F5C518', potential: '#4A9EFF', churn_risk: '#FF5267', dormant: '#7A8499' }

const segForDonut = computed(() => crm.segment?.segments || [])
const segDonutTotal = computed(() => segForDonut.value.reduce((s, v) => s + v.n, 0) || 1)
const donutSegments = computed(() => {
  let cum = 0
  return segForDonut.value.map((s) => {
    const dash = (s.n / segDonutTotal.value) * CIRCUMFERENCE
    const pct = Math.round((s.n / segDonutTotal.value) * 100)
    const seg = { ...s, dash, offset: cum, pct }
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
function getActions(grade) { return MARKETING_ACTIONS[grade] || ['해당 등급의 맞춤 캠페인을 설계하세요.'] }
</script>

<template>
  <CrmLayout title="대시보드">
    <div v-if="crm.loading" class="state-msg">데이터 로딩 중…</div>
    <template v-else-if="crm.dashboard">
      <div class="page-container">
        <div class="page-head">
          <h1>대시보드</h1>
          <p class="sub">{{ crm.dashboard.brand }} · 업로드 {{ fmtUploadedAt(crm.dashboard.uploaded_at) }}</p>
        </div>

        <div v-if="!crm.dashboard.has_data" class="empty">
          CSV를 <RouterLink to="/upload">업로드</RouterLink>하면 KPI가 표시됩니다.
        </div>

        <!-- 핵심 지표 — 2-tier -->
        <div v-if="kpis.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#E24B4A"></div>
            핵심 지표
          </div>
          <!-- primary: 4 large cards -->
          <div class="kpi-grid kpi-grid-4">
            <KpiCard
              v-for="(k, i) in primaryKpis"
              :key="i"
              :label="k.k"
              :value="k.v"
              :unit="k.unit"
              :sub="k.d"
              :variant="k.cls"
              tier="primary"
            />
          </div>
          <!-- meta: remaining smaller cards -->
          <div v-if="metaKpis.length" class="kpi-grid kpi-meta" :class="`kpi-grid-${metaKpis.length > 3 ? 4 : metaKpis.length}`">
            <KpiCard
              v-for="(k, i) in metaKpis"
              :key="i + 4"
              :label="k.k"
              :value="k.v"
              :unit="k.unit"
              :sub="k.d"
              :variant="k.cls"
              tier="meta"
            />
          </div>
        </div>

        <!-- RFM 세그먼트 — 2×2 grid -->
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
                  v-for="s in donutSegments"
                  :key="s.k"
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
              <div class="legend">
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
                </div>
                <ul class="ac-list">
                  <li v-for="(act, i) in getActions(s.k)" :key="i">{{ act }}</li>
                </ul>
              </div>
            </div>
          </div>
        </div>

        <!-- 세부 분포 -->
        <div v-if="channels.length || interests.length || segments.length" class="section-card">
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

      </div>
    </template>
  </CrmLayout>
</template>

<style scoped>
.state-msg, .empty { padding: 60px 24px; color: var(--text-3); text-align: center; }
.page-head { padding: 24px 0 8px; }
.page-head h1 { margin: 0; font-size: 22px; }
.sub { color: var(--text-3); font-size: 12.5px; margin: 4px 0 0; }

/* KPI meta row */
.kpi-meta { margin-top: 8px; }

/* RFM — donut left 200px + 2×2 grid right */
.segment-bar { display: grid; grid-template-columns: 200px 1fr; gap: 32px; align-items: start; }
.donut-wrap { display: flex; flex-direction: column; align-items: center; gap: 16px; }
.donut-svg { width: 160px; height: 160px; flex-shrink: 0; }
.donut-total-n { font-size: 18px; font-weight: 700; fill: var(--text-1); }
.donut-total-lab { font-size: 11px; fill: var(--text-3); }
.legend { display: flex; flex-direction: column; gap: 6px; width: 100%; }
.leg-row { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.leg-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.leg-lab { flex: 1; color: var(--text-2); }
.leg-pct { color: var(--text-3); font-variant-numeric: tabular-nums; }
.action-cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
.action-card {
  background: var(--surface-2);
  border-radius: 10px;
  padding: 14px 16px;
}
.ac-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.ac-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.ac-head strong { font-size: 13px; flex: 1; }
.ac-count { font-size: 11px; color: var(--text-3); }
.ac-list { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 5px; }
.ac-list li { font-size: 12px; color: var(--text-2); line-height: 1.5; }

/* 세부 분포 */
.dist-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
.dist-title { font-size: 12.5px; font-weight: 600; color: var(--text-2); margin-bottom: 12px; }
.chrow {
  display: grid;
  grid-template-columns: 120px 1fr 50px 50px;
  gap: 10px;
  align-items: center;
  padding: 8px 0;
  font-size: 12.5px;
}
.chrow .bar { height: 14px; background: var(--surface-2); border-radius: 5px; overflow: hidden; }
.chrow .bar i { display: block; height: 100%; }
.tag-list { display: flex; flex-wrap: wrap; gap: 8px; }
.tag { padding: 6px 10px; background: var(--surface-2); border-radius: 6px; font-size: 12px; }

@media (max-width: 900px) {
  .segment-bar { grid-template-columns: 1fr; }
  .dist-grid { grid-template-columns: 1fr; }
}
@media (max-width: 600px) {
  .action-cards { grid-template-columns: 1fr; }
}
</style>
