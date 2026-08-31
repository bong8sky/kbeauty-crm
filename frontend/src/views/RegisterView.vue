<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const username = ref('')
const email = ref('')
const password = ref('')
const passwordConfirm = ref('')
const auth = useAuthStore()
const router = useRouter()

async function onSubmit() {
  const result = await auth.register(username.value, email.value, password.value, passwordConfirm.value)
  if (result.ok) {
    router.push('/')
  }
}
</script>

<template>
  <div class="register-page">
    <form class="register-card" @submit.prevent="onSubmit">
      <div class="logo-area">
        <img src="@/assets/images/logo.png" alt="KIRA 로고" class="logo-img" />
        <span class="logo-text">KIRA</span>
      </div>
      <p class="sub">회원가입</p>

      <label>아이디 <span class="req">*</span></label>
      <input v-model="username" type="text" required autocomplete="username" placeholder="3자 이상" />

      <label>이메일 <span class="opt">(선택)</span></label>
      <input v-model="email" type="email" autocomplete="email" placeholder="example@email.com" />

      <label>비밀번호 <span class="req">*</span></label>
      <input v-model="password" type="password" required autocomplete="new-password" placeholder="8자 이상" />

      <label>비밀번호 확인 <span class="req">*</span></label>
      <input v-model="passwordConfirm" type="password" required autocomplete="new-password" placeholder="비밀번호 재입력" />

      <p v-if="auth.error" class="err">{{ auth.error }}</p>

      <button type="submit" class="btn primary" :disabled="auth.loading">
        {{ auth.loading ? '가입 중…' : '회원가입' }}
      </button>

      <p class="login-link">
        이미 계정이 있으신가요?
        <RouterLink to="/login">로그인</RouterLink>
      </p>
    </form>
  </div>
</template>

<style scoped>
.register-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg);
}
.register-card {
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
  margin-bottom: 4px;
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
.sub {
  margin: 0 0 16px !important;
  color: var(--text-3);
  font-size: 14px;
}
label {
  font-size: 12px;
  color: var(--text-3);
  margin-top: 8px;
}
.req {
  color: #ff5267;
}
.opt {
  color: var(--text-3);
  font-size: 11px;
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
  margin: 4px 0 0;
}
button {
  margin-top: 12px;
  justify-content: center;
}
.login-link {
  text-align: center;
  font-size: 13px;
  color: var(--text-3);
  margin-top: 4px !important;
}
.login-link a {
  color: var(--accent, #4a9eff);
  text-decoration: none;
  font-weight: 500;
}
.login-link a:hover {
  text-decoration: underline;
}
</style>
