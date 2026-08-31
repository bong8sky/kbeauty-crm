<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import CrmLayout from '@/components/CrmLayout.vue'
import { useCrmStore } from '@/stores/crm'

const crm = useCrmStore()
const router = useRouter()
const file = ref(null)

function onFileChange(e) {
  file.value = e.target.files?.[0] || null
}

async function onUpload() {
  if (!file.value) return
  await crm.uploadCsv(file.value)
}
</script>

<template>
  <CrmLayout title="업로드">
    <div class="page-container">

      <div class="page-head">
        <h1>CSV 업로드</h1>
        <p class="sub">임의의 CSV를 업로드하면 컬럼·타입을 분석하고 DB에 저장합니다.</p>
      </div>

      <!-- 업로드 영역 -->
      <div class="section-card upload-card">
        <label class="drop-zone" :class="{ 'has-file': file }">
          <input type="file" accept=".csv" class="file-input" @change="onFileChange" />
          <span class="dz-icon">{{ file ? '📄' : '📂' }}</span>
          <span class="dz-main">{{ file ? file.name : 'CSV 파일을 선택하세요' }}</span>
          <span class="dz-sub">{{ file ? (file.size / 1024).toFixed(1) + ' KB' : '.csv 형식만 지원' }}</span>
        </label>
        <button
          class="upload-btn"
          :disabled="!file || crm.loading"
          @click="onUpload"
        >
          <span v-if="crm.loading" class="spin">⏳</span>
          <span v-else>⬆</span>
          {{ crm.loading ? '분석·저장 중…' : '업로드 & 저장' }}
        </button>
      </div>

      <!-- 업로드 결과 -->
      <template v-if="crm.uploadResult">

        <!-- 파일 메타 -->
        <div class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#4A9EFF"></div>
            파일 정보
          </div>
          <div class="meta-row">
            <div class="meta-item">
              <span class="meta-label">행</span>
              <strong class="meta-val">{{ crm.uploadResult.meta?.shape?.[0]?.toLocaleString() }}</strong>
            </div>
            <div class="meta-item">
              <span class="meta-label">열</span>
              <strong class="meta-val">{{ crm.uploadResult.meta?.shape?.[1] }}</strong>
            </div>
            <div class="meta-item">
              <span class="meta-label">고객</span>
              <strong class="meta-val">{{ crm.uploadResult.import_stats?.customers?.toLocaleString() }}명</strong>
            </div>
            <div class="meta-item">
              <span class="meta-label">적재 행</span>
              <strong class="meta-val">{{ crm.uploadResult.import_stats?.rows?.toLocaleString() }}건</strong>
            </div>
          </div>
          <div class="col-list">
            <span v-for="col in crm.uploadResult.meta?.columns" :key="col" class="col-tag">{{ col }}</span>
          </div>
        </div>

        <!-- 완료 액션 -->
        <div class="section-card action-card">
          <div class="section-header">
            <div class="section-accent" style="background:#1D9E75"></div>
            저장 완료 — 다음 단계를 선택하세요
          </div>
          <div class="action-btns">
            <button class="action-btn primary" @click="router.push('/ai-recommend')">
              <span class="ab-icon">✨</span>
              <div class="ab-text">
                <strong>AI 분석 시나리오</strong>
                <span>AI가 추천한 분석 시나리오를 선택해 실행하세요</span>
              </div>
              <svg viewBox="0 0 16 16" fill="none" class="ab-arrow">
                <path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </button>
            <button class="action-btn secondary" @click="router.push('/bi')">
              <span class="ab-icon">📊</span>
              <div class="ab-text">
                <strong>대시보드 보기</strong>
                <span>KPI · RFM 세그먼트 · BI 분석 확인</span>
              </div>
              <svg viewBox="0 0 16 16" fill="none" class="ab-arrow">
                <path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </button>
          </div>
        </div>

      </template>
    </div>
  </CrmLayout>
</template>

<style scoped>
.page-head { padding: 20px 0 8px; border-bottom: 1px solid var(--border); margin-bottom: 16px; }
.page-head h1 { margin: 0; font-size: 22px; }
.sub { color: var(--text-3); font-size: 12.5px; margin: 4px 0 0; }

/* 업로드 카드 */
.upload-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 32px 24px;
}

.drop-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: 100%;
  max-width: 480px;
  padding: 32px 24px;
  border: 2px dashed var(--border-2);
  border-radius: 12px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
  text-align: center;
}
.drop-zone:hover,
.drop-zone.has-file {
  border-color: var(--violet, #9f7cff);
  background: rgba(159, 124, 255, 0.04);
}
.file-input { display: none; }
.dz-icon { font-size: 36px; line-height: 1; }
.dz-main { font-size: 14px; font-weight: 600; color: var(--text-1); word-break: break-all; }
.dz-sub { font-size: 12px; color: var(--text-4); }

.upload-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 11px 28px;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 600;
  background: var(--violet, #9f7cff);
  color: #fff;
  border: none;
  cursor: pointer;
  transition: opacity 0.15s;
}
.upload-btn:disabled { opacity: 0.45; cursor: not-allowed; }
.upload-btn:not(:disabled):hover { opacity: 0.85; }
.spin { animation: spin 1s linear infinite; display: inline-block; }
@keyframes spin { to { transform: rotate(360deg); } }

/* 파일 메타 */
.meta-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1px;
  background: var(--border);
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
  margin-bottom: 14px;
}
.meta-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 18px;
  background: var(--surface-2);
}
.meta-label { font-size: 11px; color: var(--text-3); font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; }
.meta-val { font-size: 20px; font-weight: 700; color: var(--text-1); }
.col-list { display: flex; flex-wrap: wrap; gap: 6px; }
.col-tag {
  padding: 3px 10px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 11.5px;
  color: var(--text-2);
  font-family: monospace;
}

/* 액션 버튼 */
.action-btns {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.action-btn {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 20px;
  border-radius: 12px;
  border: 2px solid transparent;
  cursor: pointer;
  text-align: left;
  transition: border-color 0.15s, background 0.15s, transform 0.12s;
  width: 100%;
}
.action-btn:hover { transform: translateX(2px); }

.action-btn.primary {
  background: rgba(159, 124, 255, 0.08);
  border-color: rgba(159, 124, 255, 0.35);
}
.action-btn.primary:hover {
  background: rgba(159, 124, 255, 0.14);
  border-color: var(--violet, #9f7cff);
}
.action-btn.secondary {
  background: var(--surface-2);
  border-color: var(--border-2);
}
.action-btn.secondary:hover {
  background: var(--bg-2);
  border-color: var(--text-3);
}

.ab-icon { font-size: 24px; flex-shrink: 0; }
.ab-text { flex: 1; display: flex; flex-direction: column; gap: 3px; }
.ab-text strong { font-size: 14px; font-weight: 700; color: var(--text-1); }
.ab-text span { font-size: 12px; color: var(--text-3); }
.ab-arrow { width: 18px; height: 18px; color: var(--text-4); flex-shrink: 0; transition: transform 0.15s, color 0.15s; }
.action-btn:hover .ab-arrow { transform: translateX(3px); color: var(--text-2); }

@media (max-width: 600px) {
  .meta-row { grid-template-columns: repeat(2, 1fr); }
}
</style>
