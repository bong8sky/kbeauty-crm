<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import CrmLayout from '@/components/CrmLayout.vue'
import { useCrmStore } from '@/stores/crm'

const crm = useCrmStore()
const router = useRouter()

const scenarios = computed(() => crm.aiRecommend?.scenarios || [])
const regenerating = ref(false)
const regenError = ref(null)

onMounted(() => crm.fetchAiRecommend())

function openScenario(id) {
  router.push({ name: 'ai-recommend-scenario', params: { scenarioId: id } })
}

async function handleRegenerate() {
  regenerating.value = true
  regenError.value = null
  try {
    await crm.regenerateAiRecommend()
  } catch (err) {
    regenError.value = err?.response?.data?.detail || '재분석 중 오류가 발생했습니다.'
  } finally {
    regenerating.value = false
  }
}
</script>

<template>
  <CrmLayout title="AI 추천">
    <div class="page-container">

      <!-- 페이지 헤더 -->
      <div class="page-head">
        <div class="head-left">
          <h1>AI 분석 추천</h1>
          <p v-if="crm.aiRecommend?.upload_name" class="sub">
            {{ crm.aiRecommend.upload_name }}
            <span v-if="crm.aiRecommend?.uploaded_at" class="sub-date">
              · {{ crm.aiRecommend.uploaded_at.slice(0, 10) }}
            </span>
          </p>
        </div>
        <button
          v-if="crm.aiRecommend?.upload_name"
          class="btn-regen"
          type="button"
          :disabled="regenerating"
          @click="handleRegenerate"
        >
          <span v-if="regenerating" class="spin" />
          <svg v-else viewBox="0 0 16 16" fill="none" class="icon-refresh">
            <path d="M13.5 2.5A6.5 6.5 0 1 1 8 1.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
            <polyline points="11,1 13.5,2.5 12,5" fill="currentColor"/>
          </svg>
          {{ regenerating ? 'AI 분석 중…' : '다시 실행' }}
        </button>
      </div>

      <p v-if="regenError" class="regen-error">{{ regenError }}</p>

      <!-- 시나리오 있을 때 -->
      <div v-if="scenarios.length" class="section-card">
        <div class="section-header">
          <div class="section-accent" style="background:#7F77DD"></div>
          분석 시나리오
        </div>

        <div class="scenarios-grid">
          <button
            v-for="s in scenarios"
            :key="s.id"
            class="scenario-card"
            @click="openScenario(s.id)"
          >
            <div class="sc-top">
              <span class="sc-num">시나리오 {{ s.id }}</span>
              <svg viewBox="0 0 16 16" fill="none" class="sc-arrow">
                <path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </div>
            <h3 class="sc-title">{{ s.title }}</h3>
            <div class="sc-method">{{ s.method }}</div>
            <p class="sc-purpose">{{ s.purpose }}</p>
            <div class="sc-cols">
              <span v-for="col in s.columns" :key="col" class="sc-col-tag">{{ col }}</span>
            </div>
          </button>
        </div>
      </div>

      <!-- 데이터 없을 때 -->
      <div v-else class="empty">
        <div class="empty-icon">🤖</div>
        <p class="empty-text">CSV를 업로드하면 AI가 분석 시나리오를 추천합니다.</p>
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
  padding: 20px 0 16px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 16px;
}
.head-left h1 {
  margin: 0 0 4px;
  font-size: 22px;
  font-weight: 700;
}
.sub {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-3);
}
.sub-date { opacity: 0.7; }

/* 다시 실행 버튼 */
.btn-regen {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 9px 18px;
  background: var(--surface-2);
  border: 1px solid var(--border-2);
  border-radius: 10px;
  color: var(--text-1);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.15s, border-color 0.15s;
}
.btn-regen:hover:not(:disabled) {
  background: var(--bg-2);
  border-color: var(--violet);
  color: var(--violet);
}
.btn-regen:disabled { opacity: 0.55; cursor: not-allowed; }
.icon-refresh { width: 15px; height: 15px; flex-shrink: 0; }

/* 에러 */
.regen-error {
  margin: 0 0 16px;
  padding: 8px 12px;
  font-size: 12px;
  color: #ff5267;
  background: rgba(255, 82, 103, 0.07);
  border-radius: 8px;
}

/* 시나리오 카드 그리드 */
.scenarios-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 16px;
}

.scenario-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 20px;
  background: var(--bg-2);
  border: 2px solid var(--border);
  border-radius: 14px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s, background 0.15s;
}
.scenario-card:hover {
  border-color: var(--violet);
  background: color-mix(in srgb, var(--violet) 5%, var(--bg-2));
  box-shadow: 0 2px 16px rgba(0,0,0,0.15);
}
.scenario-card:hover .sc-arrow {
  color: var(--violet);
  transform: translateX(3px);
}

.sc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.sc-num {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-3);
  text-transform: uppercase;
}
.sc-arrow {
  width: 16px;
  height: 16px;
  color: var(--text-4);
  transition: color 0.15s, transform 0.15s;
  flex-shrink: 0;
}

.sc-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-1);
  line-height: 1.35;
}

.sc-method {
  display: inline-block;
  padding: 3px 10px;
  background: color-mix(in srgb, var(--violet) 12%, transparent);
  color: var(--violet);
  border-radius: 20px;
  font-size: 11.5px;
  font-weight: 600;
  align-self: flex-start;
}

.sc-purpose {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-2);
  line-height: 1.55;
  flex: 1;
}

.sc-cols {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 2px;
}
.sc-col-tag {
  padding: 3px 8px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 11px;
  color: var(--text-3);
  font-family: monospace;
}

/* 스피너 */
.spin {
  display: inline-block;
  width: 13px;
  height: 13px;
  border: 2px solid var(--border-2);
  border-top-color: var(--violet);
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* 빈 상태 */
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 80px 24px;
  color: var(--text-3);
  min-height: 400px;
}
.empty-icon { font-size: 48px; line-height: 1; }
.empty-text { font-size: 14px; margin: 0; }
</style>
