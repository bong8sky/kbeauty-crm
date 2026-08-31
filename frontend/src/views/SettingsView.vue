<script setup>
import CrmLayout from '@/components/CrmLayout.vue'
import { useThemeStore } from '@/stores/theme'

const themeStore = useThemeStore()
</script>

<template>
  <CrmLayout title="설정">
    <div class="page-container">

      <div class="page-head">
        <h1>설정</h1>
        <p class="sub">화면 테마 등 프로그램 환경설정을 관리합니다.</p>
      </div>

      <div class="section-card">
        <div class="section-header">
          <div class="section-accent" style="background:#9F7CFF"></div>
          화면 테마
        </div>
        <div class="theme-row">
            <button
              type="button"
              class="theme-opt"
              :class="{ active: themeStore.theme === 'dark' }"
              @click="themeStore.setTheme('dark')"
            >
              <span class="theme-opt-icon">🌙</span>
              <span class="theme-opt-label">다크 모드</span>
              <span class="theme-opt-sub">어두운 배경, 눈의 피로 감소</span>
            </button>
            <button
              type="button"
              class="theme-opt"
              :class="{ active: themeStore.theme === 'light' }"
              @click="themeStore.setTheme('light')"
            >
              <span class="theme-opt-icon">☀️</span>
              <span class="theme-opt-label">라이트 모드</span>
              <span class="theme-opt-sub">밝은 배경, 또렷한 가독성</span>
            </button>
        </div>
      </div>

    </div>
  </CrmLayout>
</template>

<style scoped>
.theme-row { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; padding: 4px 0 16px; }
.theme-opt {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  padding: 18px 20px;
  border-radius: 12px;
  border: 1.5px solid var(--border-2);
  background: var(--surface-2);
  text-align: left;
  cursor: pointer;
  transition: border-color .15s, background .15s;
}
.theme-opt:hover { border-color: var(--violet); }
.theme-opt.active { border-color: var(--violet); background: var(--violet-soft); }
.theme-opt-icon { font-size: 22px; margin-bottom: 4px; }
.theme-opt-label { font-size: 14px; font-weight: 700; color: var(--text); }
.theme-opt-sub { font-size: 12px; color: var(--text-3); }
</style>
