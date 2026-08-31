import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { guest: true } },
  { path: '/register', name: 'register', component: () => import('@/views/RegisterView.vue'), meta: { guest: true } },
  { path: '/', name: 'home', component: () => import('@/views/HomeView.vue') },
  { path: '/upload', name: 'upload', component: () => import('@/views/UploadView.vue') },
  { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue') },
  { path: '/dashboard', redirect: '/bi' },
{ path: '/opinion', name: 'opinion', component: () => import('@/views/OpinionView.vue') },
  { path: '/ai-recommend', name: 'ai-recommend', component: () => import('@/views/AiRecommendView.vue') },
  { path: '/integrated-solution', name: 'integrated-solution', component: () => import('@/views/IntegratedSolutionView.vue') },
  { path: '/bi', name: 'bi', component: () => import('@/views/BiDashboardView.vue') },
  {
    path: '/ai-recommend/scenarios/:scenarioId',
    name: 'ai-recommend-scenario',
    component: () => import('@/views/AiScenarioDashboardView.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.user && auth.isLoggedIn) {
    await auth.fetchMe()
  }
  if (to.meta.guest) return true
  if (!auth.isLoggedIn && to.path !== '/login') {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  return true
})

export default router
