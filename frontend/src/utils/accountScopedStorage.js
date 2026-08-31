import { INTEGRATED_SOLUTION_STORAGE_KEY } from './integratedSolution'

// 계정마다 새로 생성되는 AI 결과 캐시 키 목록.
// 로그인·로그아웃·인증 만료 시점에 항상 비워서, 같은 브라우저에서 계정을 바꿔도
// 이전 계정이 생성한 AI 인사이트/솔루션이 보이지 않도록 한다.
const ACCOUNT_SCOPED_KEYS = [INTEGRATED_SOLUTION_STORAGE_KEY, 'kbeauty_insights']

export function clearAccountScopedCache() {
  ACCOUNT_SCOPED_KEYS.forEach((key) => localStorage.removeItem(key))
}
