// 백엔드 서버 주소.
// .env.production / .env.development 의 VITE_API_BASE_URL 로 주입한다.
// 값이 비어 있으면 상대 경로('/api/...')로 호출한다 → 개발 서버 프록시,
// 또는 Django가 SPA를 직접 서빙하는 배포 형태에서 그대로 동작한다.
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

export default API_BASE_URL
