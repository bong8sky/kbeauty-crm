<script setup>
import { onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import CrmLayout from '@/components/CrmLayout.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
onMounted(() => auth.fetchMe())
</script>

<template>
  <CrmLayout title="홈">
    <div class="home">
      <h1>안녕하세요, {{ auth.user?.username || '사용자' }}님</h1>
      <p>CSV를 업로드하면 컬럼 분석·DB 저장 후 대시보드가 자동으로 갱신됩니다.</p>
      <div class="links">
        <RouterLink to="/upload" class="btn primary">📊 데이터 업로드 & 분석</RouterLink>
        <RouterLink to="/dashboard" class="btn">대시보드</RouterLink>
        <RouterLink to="/segment" class="btn">세그먼트</RouterLink>
      </div>
    </div>
  </CrmLayout>
</template>

<style scoped>
.home {
  padding: 48px 32px;
  text-align: center;
}
.home h1 {
  font-size: 28px;
  margin-bottom: 8px;
}
.home p {
  color: var(--text-3);
  margin-bottom: 28px;
}
.links {
  display: flex;
  gap: 12px;
  justify-content: center;
  flex-wrap: wrap;
}
</style>
