<script setup>
import { ref } from 'vue'
import { useRoute, useRouter, RouterLink } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const username = ref('')
const password = ref('')
const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

async function onSubmit() {
  const ok = await auth.login(username.value, password.value)
  if (ok) {
    router.push(route.query.redirect || '/')
  }
}
</script>

<template>
  <div class="login-page">
    <form class="login-card" @submit.prevent="onSubmit">
      <div class="logo-area">
        <img src="@/assets/images/logo.png" alt="KIRA 로고" class="logo-img" />
        <span class="logo-text">KIRA</span>
      </div>
      <label>아이디</label>
      <input v-model="username" type="text" required autocomplete="username" />
      <label>비밀번호</label>
      <input v-model="password" type="password" required autocomplete="current-password" />
      <p v-if="auth.error" class="err">{{ auth.error }}</p>
      <button type="submit" class="btn primary" :disabled="auth.loading">
        {{ auth.loading ? '로그인 중…' : '로그인' }}
      </button>
      <p class="register-link">
        계정이 없으신가요?
        <RouterLink to="/register">회원가입</RouterLink>
      </p>
    </form>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg);
}
.login-card {
  width: 360px;
  padding: 32px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.logo-area {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 20px;
}
.logo-img {
  height: 33px;
  width: auto;
  object-fit: contain;
}
.logo-text {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--text);
}
.hint {
  margin: 0 0 12px !important;
  font-size: 12px !important;
  line-height: 1.5;
}
label {
  font-size: 12px;
  color: var(--text-3);
  margin-top: 8px;
}
input {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--border-2);
  background: var(--bg-2);
  color: var(--text);
  font-size: 14px;
}
.err {
  color: #ff7a89;
  font-size: 12px;
}
button {
  margin-top: 12px;
  justify-content: center;
}
.register-link {
  text-align: center;
  font-size: 13px;
  color: var(--text-3);
  margin-top: 4px !important;
}
.register-link a {
  color: var(--accent, #4a9eff);
  text-decoration: none;
  font-weight: 500;
}
.register-link a:hover {
  text-decoration: underline;
}
</style>
