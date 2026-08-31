<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter, RouterLink } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import logoIcon from '@/assets/images/logo-icon.png'

defineProps({ title: { type: String, default: 'K뷰티 CRM' } })

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const showDeleteConfirm = ref(false)

const navGroups = [
  {
    label: null,
    items: [{ to: '/bi', label: '대시보드', icon: '📊' }],
  },
  {
    label: '분석 도구',
    items: [
      { to: '/opinion', label: '여론', icon: '💬' },
      { to: '/ai-recommend', label: 'AI추천', icon: '✨' },
      { to: '/integrated-solution', label: '통합솔루션', icon: '🔮' },
    ],
  },
  {
    label: '관리',
    items: [
      { to: '/upload', label: '업로드', icon: '📁' },
      { to: '/settings', label: '설정', icon: '⚙️' },
    ],
  },
]

const activePath = computed(() => route.path)

function logout() {
  auth.logout()
  router.push('/login')
}

async function confirmDeleteAccount() {
  const result = await auth.deleteAccount()
  if (result.ok) {
    router.push('/login')
  }
  showDeleteConfirm.value = false
}
</script>

<template>
  <div class="app">
    <aside class="side">
      <RouterLink to="/" class="logo" title="홈">
        <img :src="logoIcon" alt="로고" class="logo-img" />
        <span class="logo-name">KIRA</span>
      </RouterLink>
      <div class="logo-divider" />
      <template v-for="group in navGroups" :key="group.label ?? 'main'">
        <div v-if="group.label" class="side-group-label">{{ group.label }}</div>
        <RouterLink
          v-for="item in group.items"
          :key="item.to"
          :to="item.to"
          class="nav-btn"
          :class="{ active: activePath.startsWith(item.to) }"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span class="nav-label">{{ item.label }}</span>
        </RouterLink>
      </template>
      <div class="spacer" />
    </aside>
    <div class="main">
      <header class="topbar">
        <div class="brand">{{ title }}</div>
        <div class="grow" />
        <span v-if="auth.user" class="time">{{ auth.user.username }}</span>
        <button v-if="auth.user" class="btn sm ghost" @click="logout">로그아웃</button>
        <button v-if="auth.user" class="btn sm danger" @click="showDeleteConfirm = true">회원탈퇴</button>
      </header>
      <slot />
    </div>

    <!-- 회원탈퇴 확인 모달 -->
    <div v-if="showDeleteConfirm" class="modal-overlay" @click.self="showDeleteConfirm = false">
      <div class="modal">
        <h3>회원탈퇴</h3>
        <p>정말 탈퇴하시겠습니까?<br />업로드한 모든 데이터가 함께 삭제됩니다.</p>
        <div class="modal-actions">
          <button class="btn sm ghost" @click="showDeleteConfirm = false">취소</button>
          <button class="btn sm danger" :disabled="auth.loading" @click="confirmDeleteAccount">
            {{ auth.loading ? '삭제 중…' : '탈퇴 확인' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.logo {
  background: none;
  /* nav-btn과 동일한 박스 모델(border-left 3px + padding-left 17px)로 좌측 시작 위치를 맞춤 */
  border-left: 0px solid transparent;
  padding: 8px 14px 8px 0px;
  margin: 0 0 4px 0;
  width: 100%;
  height: auto;
  display: flex;
  align-items: center;
  gap: 10px;
  box-sizing: border-box;
}
.logo-img {
  /* 이미지 자체가 원본 비율(약 0.87)로 트리밍되어 있어 width만 고정하고 height는 비율에 맞춰 자동 계산
     (정사각형으로 강제하면 object-fit이 좌우에만 여백을 더 줘서 왼쪽이 비어 보이는 문제가 생김) */
  width: 26px;
  height: auto;
  flex-shrink: 0;
}
.logo-divider {
  height: 1px;
  margin: 1px 14px 8px;
  background: var(--border);
}
/* topbar 구분선(하단 border)을 로고 구분선과 같은 높이로 맞추기 위해 topbar를 키움 */
.topbar {
  height: 63px;
}
.brand {
  font-size: 16px;
  position: relative;
  top: 3px;
}
.topbar .btn.sm {
  padding: 8px 16px;
  font-size: 13px;
}
/* 로고는 그대로 두고, nav 아이템들을 로고의 시각적 시작 위치에 맞춰 우측으로 이동 */
.nav-btn {
  padding-left: 28px;
}
.side-group-label {
  padding-left: 24px;
}
.logo-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: 0.5px;
  white-space: nowrap;
}
.btn.danger {
  background: transparent;
  color: #ff5267;
  border: 1px solid #ff5267;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  margin-left: 6px;
}
.btn.danger:hover {
  background: #ff526720;
}
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.55);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}
.modal {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 28px 32px;
  min-width: 300px;
  max-width: 400px;
}
.modal h3 {
  margin: 0 0 12px;
  font-size: 16px;
  color: #ff5267;
}
.modal p {
  margin: 0 0 20px;
  font-size: 14px;
  color: var(--text-2);
  line-height: 1.6;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
