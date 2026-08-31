<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import CrmLayout from '@/components/CrmLayout.vue'
import WordCloud from '@/components/WordCloud.vue'
import { useSocialStore } from '@/stores/social'

const social = useSocialStore()

const keywordInput = ref('')
let pollTimer = null

// ── 기본 집계 ─────────────────────────────────────────
const isBusy = computed(
  () => social.collectStatus.running || social.analyzeStatus.running,
)

// ── 시간 기반 가상 진행률 ─────────────────────────────
// 백엔드가 수집·분석을 단일 태스크로 처리해 단계 구분이 안 되므로
// 시간 경과에 따라 1단계(수집) → 2단계(분석)를 자동 전환
const fakeProgress = ref(0)   // 0–100
const displayStep  = ref(0)   // 0=대기, 1=수집, 2=분석, 3=완료
let fakeTimer = null

function startFakeProgress() {
  fakeProgress.value = 2
  displayStep.value  = 1
  clearInterval(fakeTimer)
  // 500ms마다 0.6%씩 증가 → 약 70초에 88% 도달 (선형)
  fakeTimer = setInterval(() => {
    fakeProgress.value = Math.min(88, fakeProgress.value + 0.6)
    displayStep.value  = fakeProgress.value < 50 ? 1 : 2
  }, 500)
}

function stopFakeProgress() {
  clearInterval(fakeTimer)
  fakeTimer = null
  fakeProgress.value = 100
  displayStep.value  = 3
  setTimeout(() => {
    fakeProgress.value = 0
    displayStep.value  = 0
  }, 1400)
}

// isBusy가 false로 바뀌면 완료 처리
watch(isBusy, (busy) => {
  if (!busy && fakeProgress.value > 0) stopFakeProgress()
})
const trustedCount = computed(() => social.trustSummary?.trusted ?? 0)
const positivePct  = computed(() => social.sentimentSummary?.positive_pct ?? 0)
const negativePct  = computed(() => social.sentimentSummary?.negative_pct ?? 0)
const neutralPct   = computed(() => social.sentimentSummary?.neutral_pct ?? 0)
const noiseRate    = computed(() => social.trustSummary?.noise_rate ?? 0)

const statusMessage = computed(() => {
  if (social.collectStatus.running) return social.collectStatus.message
  if (social.analyzeStatus.running) return social.analyzeStatus.message
  const am = social.analyzeStatus.message
  if (am && am !== '대기 중') return am
  return social.collectStatus.message
})

// ── 키워드 원본 ───────────────────────────────────────
const negKeywords = computed(() => social.extractedKeywords || [])
const posKeywords = computed(() => social.extractedPositiveKeywords || [])

// ── Bigram 표시 형식 변환: "틴트_발색" → "틴트 → 발색" ──
function displayWord(word) {
  return word.includes('_') ? word.replace('_', ' → ') : word
}

// ── 워드클라우드용 데이터 (표시용 단어로 매핑) ──────────
const negCloudWords = computed(() =>
  negKeywords.value.map((kw) => ({ word: displayWord(kw.word), count: kw.count })),
)
const posCloudWords = computed(() =>
  posKeywords.value.map((kw) => ({ word: displayWord(kw.word), count: kw.count })),
)

// ── AI 인사이트 파싱 ──────────────────────────────────
const parsedInsights = computed(() => {
  const text = social.insights
  if (!text) return []
  // "1. 제목: ...\n   근거: ...\n   액션: ..." 블록 분리
  const blocks = text.split(/\n(?=\d+\.\s)/).filter(Boolean)
  return blocks.map((block) => {
    const titleMatch  = block.match(/제목:\s*(.+)/)
    const reasonMatch = block.match(/근거:\s*([\s\S]+?)(?=\n\s*액션:|$)/)
    const actionMatch = block.match(/액션:\s*([\s\S]+?)(?=\n\d+\.|$)/)
    return {
      title : titleMatch  ? titleMatch[1].trim()  : block.split('\n')[0].trim(),
      reason: reasonMatch ? reasonMatch[1].trim()  : '',
      action: actionMatch ? actionMatch[1].trim()  : '',
    }
  })
})

// ── 제품별 감성 분포 (store에 추가 필요) ─────────────
const productMap = computed(() => social.productSentimentMap || {})
const productMapEntries = computed(() =>
  Object.entries(productMap.value).filter(
    ([, d]) => d.positive > 0 || d.negative > 0,
  ),
)

// ── 이벤트 핸들러 ─────────────────────────────────────
async function handleReset() {
  if (!confirm('수집된 여론 분석 데이터를 모두 삭제하시겠습니까?\n(키워드 설정은 유지됩니다)')) return
  await social.resetData()
}

async function addKeyword() {
  const kw = keywordInput.value.trim()
  if (!kw) return
  const ok = await social.addKeyword(kw)
  if (ok) keywordInput.value = ''
}

async function handleStartCollect() {
  await social.startCollect()
  startFakeProgress()
  startPolling()
}

async function handleStartAnalyze() {
  await social.startAnalyze()
  startFakeProgress()
  startPolling()
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(async () => {
    const collect = await social.fetchCollectStatus()
    const analyze = await social.fetchAnalyzeStatus()
    if (!collect.running && !analyze.running) {
      stopPolling()
      await social.fetchSummaries()
    }
  }, 2000)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

onMounted(async () => {
  await social.refreshAll()
  if (social.collectStatus.running || social.analyzeStatus.running) {
    startPolling()
  }
})
onUnmounted(() => { stopPolling(); clearInterval(fakeTimer) })
</script>

<template>
  <CrmLayout title="여론·인사이트">
    <div class="page-wrap">
    <div class="page-head">
      <h1>유튜브 여론 분석</h1>
      <p class="sub">키워드 검색 수집 → 신뢰도 스코어링 → 감성 분석 → 핵심 키워드 추출</p>
    </div>

    <!-- 여론 현황 KPI -->
    <div class="section-card kpi-section">
      <div class="section-header">
        <div class="section-accent" style="background:#EF9F27"></div>
        여론 현황
      </div>
      <div class="kpi-grid kpi-grid-4">
        <div class="opinion-kpi hi">
          <div class="k">신뢰 댓글</div>
          <div class="v tnum">{{ trustedCount }}<small>건</small></div>
          <div class="d">전체 {{ social.trustSummary?.total ?? 0 }}건 중</div>
        </div>
        <div class="opinion-kpi">
          <div class="k">긍정 비율</div>
          <div class="v tnum">{{ positivePct }}<small>%</small></div>
          <div class="d pos">{{ social.sentimentSummary?.positive ?? 0 }}건</div>
        </div>
        <div class="opinion-kpi">
          <div class="k">부정 비율</div>
          <div class="v tnum">{{ negativePct }}<small>%</small></div>
          <div class="d neg">{{ social.sentimentSummary?.negative ?? 0 }}건</div>
        </div>
        <div class="opinion-kpi">
          <div class="k">노이즈 비율</div>
          <div class="v tnum">{{ noiseRate }}<small>%</small></div>
          <div class="d">중립 {{ neutralPct }}%</div>
        </div>
      </div>
    </div>

    <div class="content">
      <div class="main-col">

        <!-- 키워드 수집 관리 -->
        <div class="panel">
          <div class="panel-h">
            <h3>키워드 수집 관리</h3>
            <span class="more">{{ social.keywordConfigs.length }}개 등록</span>
          </div>
          <div class="kw-input-row">
            <input
              v-model="keywordInput"
              placeholder="수집할 키워드 입력 (예: 롬앤 무드크림)"
              @keydown.enter="addKeyword"
            />
            <button class="btn sm primary" type="button" @click="addKeyword">+ 추가</button>
          </div>
          <p v-if="social.error" class="form-error">{{ social.error }}</p>
          <div class="kw-list">
            <span v-if="!social.keywordConfigs.length" class="muted-inline">등록된 키워드 없음</span>
            <div v-for="kw in social.keywordConfigs" :key="kw.id" class="kw-item">
              {{ kw.keyword }}
              <button type="button" class="del" aria-label="삭제" @click="social.deleteKeyword(kw.id)">×</button>
            </div>
          </div>
          <!-- 진행 중: 스텝 인디케이터 -->
          <div v-if="isBusy || displayStep === 3" class="run-progress">
            <div class="run-steps">
              <div class="rs" :class="{ active: displayStep === 1, done: displayStep > 1 }">
                <div class="rs-dot">
                  <span v-if="displayStep > 1" class="check">✓</span>
                  <span v-else-if="displayStep === 1" class="pulse-dot" />
                  <span v-else>1</span>
                </div>
                <span class="rs-lbl">유튜브 수집</span>
              </div>
              <div class="rs-line" :class="{ on: displayStep >= 2 }" />
              <div class="rs" :class="{ active: displayStep === 2, done: displayStep >= 3 }">
                <div class="rs-dot">
                  <span v-if="displayStep >= 3" class="check">✓</span>
                  <span v-else-if="displayStep === 2" class="pulse-dot" />
                  <span v-else>2</span>
                </div>
                <span class="rs-lbl">AI 감성 분석</span>
              </div>
              <div class="rs-line" :class="{ on: displayStep >= 3 }" />
              <div class="rs" :class="{ done: displayStep >= 3 }">
                <div class="rs-dot">
                  <span v-if="displayStep >= 3" class="check">✓</span>
                  <span v-else>3</span>
                </div>
                <span class="rs-lbl">완료</span>
              </div>
            </div>
            <div class="run-bar-wrap">
              <div class="run-bar-fill" :style="{ width: fakeProgress + '%' }" />
            </div>
            <p class="run-msg">
              {{ displayStep === 3 ? '✓ 분석 완료!' : statusMessage }}
            </p>
          </div>

          <!-- 대기 중: 버튼 -->
          <div v-else class="collect-foot">
            <span class="collect-status">✓ {{ statusMessage }}</span>
            <button class="btn sm danger" type="button" :disabled="isBusy" @click="handleReset">초기화</button>
            <button class="btn sm primary" type="button" :disabled="isBusy" @click="handleStartCollect">▶ 수집 + 분석</button>
          </div>
        </div>

        <!-- 부정 키워드 -->
        <div class="panel">
          <div class="panel-h">
            <h3>부정 키워드 <span class="attr-label">(불만 속성)</span></h3>
            <span class="more">신뢰 댓글 기준</span>
          </div>

          <div v-if="social.loading" class="panel-b muted">로딩 중...</div>
          <div v-else-if="negCloudWords.length" class="panel-b">
            <WordCloud :words="negCloudWords" :palette="['#ff7a89', '#ff5267', '#ffa8b3']" :max-words="60" :height="420" />
          </div>
          <div v-else class="panel-b muted">부정 키워드가 없습니다.</div>
        </div>

        <!-- 긍정 키워드 -->
        <div class="panel">
          <div class="panel-h">
            <h3>긍정 키워드 <span class="attr-label">(만족 속성)</span></h3>
            <span class="more">신뢰 댓글 기준</span>
          </div>

          <div v-if="social.loading" class="panel-b muted">로딩 중...</div>
          <div v-else-if="posCloudWords.length" class="panel-b">
            <WordCloud :words="posCloudWords" :palette="['#3DDBC9', '#4fd1c5', '#7fe8de']" :max-words="60" :height="420" />
          </div>
          <div v-else class="panel-b muted">긍정 키워드가 없습니다.</div>
        </div>

      </div><!-- /main-col -->

      <aside class="side-col">
        <!-- 신뢰도 요약 -->
        <div class="panel">
          <div class="panel-h"><h3>신뢰도 요약</h3></div>
          <div class="panel-b summary-list">
            <div class="summary-row">
              <span>전체 댓글</span>
              <strong class="tnum">{{ social.trustSummary?.total ?? 0 }}</strong>
            </div>
            <div class="summary-row">
              <span>신뢰 댓글</span>
              <strong class="tnum pos">{{ social.trustSummary?.trusted ?? 0 }}</strong>
            </div>
            <div class="summary-row">
              <span>노이즈</span>
              <strong class="tnum neg">{{ social.trustSummary?.noisy ?? 0 }}</strong>
            </div>
          </div>
        </div>

        <!-- 감성 분포 -->
        <div class="panel">
          <div class="panel-h"><h3>감성 분포</h3></div>
          <div class="panel-b sentiment-bars">
            <div class="sent-row">
              <span>긍정</span>
              <div class="bar"><i class="p" :style="{ width: positivePct + '%' }" /></div>
              <span class="tnum">{{ positivePct }}%</span>
            </div>
            <div class="sent-row">
              <span>부정</span>
              <div class="bar"><i class="n" :style="{ width: negativePct + '%' }" /></div>
              <span class="tnum">{{ negativePct }}%</span>
            </div>
            <div class="sent-row">
              <span>중립</span>
              <div class="bar"><i class="u" :style="{ width: neutralPct + '%' }" /></div>
              <span class="tnum">{{ neutralPct }}%</span>
            </div>
          </div>
        </div>

        <!-- AI 인사이트 -->
        <div class="panel">
          <div class="panel-h">
            <h3>AI 마케팅 인사이트</h3>
            <button
              class="btn sm primary"
              type="button"
              :disabled="social.insightsLoading"
              @click="social.fetchInsights()"
            >
              {{ social.insightsLoading ? '생성 중...' : '✦ 생성' }}
            </button>
          </div>
          <div v-if="social.insightsLoading" class="panel-b muted">GPT 분석 중...</div>
          <div v-else-if="parsedInsights.length" class="insight-list">
            <div v-for="(ins, i) in parsedInsights" :key="i" class="insight-card">
              <div class="ins-title">{{ ins.title }}</div>
              <div v-if="ins.reason" class="ins-section">
                <span class="ins-label">근거</span>
                <span class="ins-text">{{ ins.reason }}</span>
              </div>
              <div v-if="ins.action" class="ins-section">
                <span class="ins-label act">액션</span>
                <span class="ins-text">{{ ins.action }}</span>
              </div>
            </div>
          </div>
          <div v-else class="panel-b muted">생성 버튼을 눌러 AI 인사이트를 확인하세요.</div>
        </div>

        <!-- [추가] 제품별 감성 분포 -->
        <div v-if="productMapEntries.length" class="panel">
          <div class="panel-h"><h3>제품별 감성</h3></div>
          <div class="panel-b product-list">
            <div
              v-for="[product, data] in productMapEntries"
              :key="product"
              class="product-row"
            >
              <div class="product-name">{{ product }}</div>
              <!-- 긍/부정 비율 바 -->
              <div class="product-bar-wrap">
                <div
                  class="product-bar-pos"
                  :style="{ width: (data.positive / (data.positive + data.negative) * 100) + '%' }"
                />
              </div>
              <div class="product-counts">
                <span class="pos">↑{{ data.positive }}</span>
                <span class="neg">↓{{ data.negative }}</span>
              </div>
              <!-- 주요 불만 속성 태그 -->
              <div v-if="data.top_complaint_attrs?.length" class="product-attrs">
                <span class="attr-title">불만:</span>
                <span
                  v-for="attr in data.top_complaint_attrs"
                  :key="attr"
                  class="attr-chip neg"
                >{{ attr }}</span>
              </div>
              <!-- 주요 만족 속성 태그 -->
              <div v-if="data.top_praise_attrs?.length" class="product-attrs">
                <span class="attr-title">만족:</span>
                <span
                  v-for="attr in data.top_praise_attrs"
                  :key="attr"
                  class="attr-chip pos"
                >{{ attr }}</span>
              </div>
            </div>
          </div>
        </div>

      </aside>
    </div>
    </div><!-- /page-wrap -->
  </CrmLayout>
</template>

<style scoped>
.kpi-section { flex-shrink: 0; margin: 12px 40px 0; border-radius: 10px; padding: 14px 18px; }
.opinion-kpi {
  background: var(--surface-2);
  border-radius: 8px;
  padding: 14px 16px;
}
.opinion-kpi .k { font-size: 11.5px; color: var(--text-3); margin-bottom: 4px; }
.opinion-kpi .v { font-size: 22px; font-weight: 700; letter-spacing: -.02em; }
.opinion-kpi .v small { font-size: 11.5px; font-weight: 500; color: var(--text-3); margin-left: 2px; }
.opinion-kpi .d { font-size: 11.5px; margin-top: 2px; color: var(--text-3); }
.opinion-kpi .d.pos { color: var(--mint); }
.opinion-kpi .d.neg { color: #ff7a89; }
.opinion-kpi.hi { background: linear-gradient(160deg, rgba(61,219,201,.08), var(--surface-2) 80%); }

.page-wrap {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 52px);
  overflow: hidden;
}
.page-head {
  flex-shrink: 0;
  padding: 18px 40px 4px;
}
.page-head h1 {
  margin: 0;
  font-size: 22px;
}
.sub {
  color: var(--text-3);
  font-size: 12.5px;
  margin: 6px 0 0;
}
.stats-row {
  flex-shrink: 0;
}
.content {
  flex: 1;
  min-height: 0;
  padding: 18px 40px 0;
  display: grid;
  grid-template-columns: 2fr 3fr;
  gap: 18px;
  align-items: stretch;
  overflow: hidden;
}
@media (max-width: 960px) {
  .content { grid-template-columns: 1fr; overflow-y: auto; }
}
.main-col,
.side-col {
  display: flex;
  flex-direction: column;
  gap: 18px;
  overflow-y: auto;
  padding-bottom: 24px;
}
.main-col .panel:last-child {
  flex: 1;
}
.form-error {
  padding: 0 16px 8px;
  font-size: 12px;
  color: #ff7a89;
  margin: 0;
}
.muted,
.muted-inline {
  color: var(--text-3);
  font-size: 12px;
}
.muted-inline { padding: 4px 0; }

/* 패널 헤더 보조 레이블 */
.attr-label {
  font-size: 11px;
  color: var(--text-3);
  font-weight: 400;
  margin-left: 4px;
}

/* ── 초기화 버튼 ─────────────────────────── */
.btn.danger {
  background: rgba(255, 82, 103, 0.15);
  color: #ff7a89;
  border: 1px solid rgba(255, 82, 103, 0.35);
}
.btn.danger:hover:not(:disabled) {
  background: rgba(255, 82, 103, 0.28);
}

/* ── 분할 버튼 ───────────────────────────── */
.split-btn-wrap {
  position: relative;
  display: flex;
}
.split-main {
  border-radius: 6px 0 0 6px !important;
  border-right: 1px solid rgba(255,255,255,.2) !important;
}
.split-arrow {
  border-radius: 0 6px 6px 0 !important;
  padding: 0 8px !important;
  font-size: 13px;
  min-width: unset;
  transition: background .15s;
}
.split-arrow.open {
  background: rgba(255,255,255,.15);
}
.split-dropdown {
  position: absolute;
  right: 0;
  top: calc(100% + 4px);
  background: var(--surface-1, #1a1f35);
  border: 1px solid var(--border, #2e3347);
  border-radius: 6px;
  overflow: hidden;
  box-shadow: 0 6px 18px rgba(0,0,0,.35);
  z-index: 10;
  min-width: 120px;
}
.split-option {
  display: block;
  width: 100%;
  padding: 8px 14px;
  text-align: left;
  background: none;
  border: none;
  color: var(--text-1, #e2e8f0);
  font-size: 12.5px;
  cursor: pointer;
  white-space: nowrap;
}
.split-option:hover {
  background: var(--surface-2, #232840);
}

/* ── 진행 스텝 인디케이터 ────────────────── */
.run-progress {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 14px 20px 16px;
  background: rgba(159,124,255,.05);
  border-top: 1px solid var(--border);
}
.run-steps {
  display: flex;
  align-items: center;
  width: 100%;
  max-width: 420px;
}
.rs {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}
.rs-dot {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 2px solid var(--border-2);
  background: var(--surface-2);
  color: var(--text-4);
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  transition: all .3s;
}
.rs.active .rs-dot {
  border-color: var(--violet, #9f7cff);
  color: var(--violet, #9f7cff);
  background: rgba(159,124,255,.1);
  animation: step-pulse 1.8s ease-in-out infinite;
}
.rs.done .rs-dot {
  border-color: var(--mint);
  background: var(--mint);
  color: #fff;
}
@keyframes step-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(159,124,255,.4); }
  50%       { box-shadow: 0 0 0 7px rgba(159,124,255,.0); }
}
.rs-lbl {
  font-size: 11px;
  color: var(--text-4);
  white-space: nowrap;
}
.rs.active .rs-lbl { color: var(--violet, #9f7cff); font-weight: 600; }
.rs.done   .rs-lbl { color: var(--mint); }

/* 단계 연결선 */
.rs-line {
  flex: 1;
  height: 2px;
  background: var(--border-2);
  margin-bottom: 18px;
  transition: background .4s;
}
.rs-line.on { background: var(--mint); }

/* pulse-dot (active 단계 내부 애니메이션) */
.pulse-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--violet, #9f7cff);
  display: block;
  animation: dot-blink .9s ease-in-out infinite;
}
@keyframes dot-blink {
  0%, 100% { opacity: 1; transform: scale(1); }
  50%       { opacity: .4; transform: scale(.7); }
}
.check { font-size: 14px; }

/* 진행 바 */
.run-bar-wrap {
  width: 100%;
  max-width: 420px;
  height: 4px;
  background: var(--surface-2);
  border-radius: 2px;
  overflow: hidden;
}
.run-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--mint), var(--violet, #9f7cff));
  border-radius: 2px;
  transition: width 0.45s linear;
}
.run-msg {
  font-size: 12px;
  color: var(--text-3);
  margin: 0;
  animation: txt-fade 1.5s ease-in-out infinite;
}
@keyframes txt-fade {
  0%, 100% { opacity: 1; }
  50%       { opacity: .55; }
}

/* ── 신뢰도 요약 ─────────────────────────── */
.summary-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.summary-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: var(--text-2);
}
.summary-row strong.pos { color: var(--mint); }
.summary-row strong.neg { color: #ff7a89; }

/* ── 감성 분포 바 ────────────────────────── */
.sentiment-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sent-row {
  display: grid;
  grid-template-columns: 40px 1fr 44px;
  gap: 10px;
  align-items: center;
  font-size: 12px;
  color: var(--text-2);
}
.sent-row .bar {
  height: 8px;
  background: var(--surface-2);
  border-radius: 4px;
  overflow: hidden;
}
.sent-row .bar i {
  display: block;
  height: 100%;
  border-radius: 4px;
}
.sent-row .bar .p { background: var(--mint); }
.sent-row .bar .n { background: #ff5267; }
.sent-row .bar .u { background: #5a6478; }
.sent-row .tnum {
  text-align: right;
  color: var(--text-3);
  font-size: 11px;
}

/* ── AI 인사이트 ─────────────────────────── */
.insight-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 0 16px 16px;
}
.insight-card {
  background: var(--surface-2, #1e2235);
  border: 1px solid var(--border, #2e3347);
  border-radius: 8px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.ins-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--mint, #4fd1c5);
  line-height: 1.4;
}
.ins-section {
  display: flex;
  gap: 6px;
  align-items: flex-start;
}
.ins-label {
  flex-shrink: 0;
  font-size: 10px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
  margin-top: 1px;
  background: rgba(79, 209, 197, 0.12);
  color: var(--mint, #4fd1c5);
}
.ins-label.act {
  background: rgba(255, 165, 0, 0.12);
  color: #ffa500;
}
.ins-text {
  font-size: 11.5px;
  color: var(--text-2, #a0aec0);
  line-height: 1.6;
}

/* ── 제품별 감성 분포 ────────────────────── */
.product-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.product-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.product-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-1, #e2e8f0);
}
.product-bar-wrap {
  height: 5px;
  background: rgba(255, 82, 103, 0.25);
  border-radius: 3px;
  overflow: hidden;
}
.product-bar-pos {
  height: 100%;
  background: var(--mint, #4fd1c5);
  border-radius: 3px;
  transition: width 0.4s ease;
}
.product-counts {
  display: flex;
  gap: 8px;
  font-size: 11px;
}
.product-counts .pos { color: var(--mint); }
.product-counts .neg { color: #ff7a89; }

/* 속성 태그 줄 */
.product-attrs {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}
.attr-title {
  font-size: 10.5px;
  color: var(--text-3);
  margin-right: 2px;
}
.attr-chip {
  font-size: 10.5px;
  padding: 1px 7px;
  border-radius: 10px;
}
.attr-chip.neg {
  background: rgba(255, 82, 103, 0.12);
  color: #ff9aaa;
}
.attr-chip.pos {
  background: rgba(79, 209, 197, 0.10);
  color: var(--mint, #4fd1c5);
}
</style>