<script setup>
import { computed, onMounted } from 'vue'
import CrmLayout from '@/components/CrmLayout.vue'
import { useCrmStore } from '@/stores/crm'

const crm = useCrmStore()
onMounted(() => crm.fetchSegment())

const segments = computed(() => crm.segment?.segments || [])
const skinDist = computed(() => crm.segment?.skin_dist || [])
</script>

<template>
  <CrmLayout title="세그먼트">
    <div class="page-head"><h1>세그먼트 분석</h1></div>
    <div class="content">
      <div class="panel">
        <div class="panel-h"><h3>RFM 등급</h3></div>
        <div class="panel-b grid">
          <div v-for="s in segments" :key="s.k" class="card" :style="{ borderColor: s.col }">
            <span>{{ s.lab }}</span>
            <strong>{{ s.n }}</strong>
          </div>
          <p v-if="!segments.length" class="muted">업로드된 데이터가 없습니다.</p>
        </div>
      </div>
      <div class="panel">
        <div class="panel-h"><h3>피부 타입</h3></div>
        <div class="panel-b grid">
          <div v-for="s in skinDist" :key="s.k" class="card">
            <span>{{ s.lab }}</span>
            <strong>{{ s.n }}</strong>
          </div>
        </div>
      </div>
    </div>
  </CrmLayout>
</template>

<style scoped>
.page-head { padding: 18px 24px; }
.content { padding: 0 24px 40px; display: grid; gap: 18px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px; }
.card {
  padding: 14px;
  background: var(--surface-2);
  border-radius: 8px;
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.card strong { font-size: 20px; }
.muted { color: var(--text-3); }
</style>
