# K-Beauty CRM

뷰티 브랜드(롬앤)를 위한 고객 관리 + 유튜브 여론 분석 통합 플랫폼입니다.  
CSV 기반 고객 데이터 분석, RFM 세그먼트, 유튜브 댓글 감성 분석, GPT 마케팅 솔루션을 제공합니다.

---

## 기술 스택

| 구분 | 기술 |
|------|------|
| 백엔드 | Django 6.0.4, Django REST Framework, JWT 인증 |
| 프론트엔드 | Vue 3, Vite, Pinia, Vue Router, Axios |
| AI / ML | KoELECTRA (감성 분석), TF-IDF (키워드 추출), GPT-5.4-mini (인사이트) |
| 데이터 수집 | YouTube Data API v3 |
| 데이터베이스 | SQLite |
| 환경변수 | python-dotenv |

---

## 주요 기능

### 1. 고객 분석 대시보드
- 전체 고객 수, 활성/휴면 비율 요약
- RFM 세그먼트 분포 (VIP / 충성 / 잠재 / 이탈위험 / 휴면)
- 피부 타입 분포 (건성 / 지성 / 민감성 / 복합성 / 중성)
- 월별 구매 추이 및 채널별 분포

### 2. CSV 업로드 & AI 분석 추천
- 고객 데이터 CSV 업로드 및 자동 임포트
- 컬럼 자동 분석 (변수 유형 판별: 명목형 / 순서형 / 연속형 / 시계열)
- GPT 기반 통계 분석 기법 3가지 추천
- AI 시나리오 대시보드 (업로드 데이터 기반 분석 시나리오 생성)

### 3. 고객 세그먼트
- RFM 기반 세그먼트 자동 분류
- 세그먼트별 고객 목록 및 상세 정보
- 이탈 위험 고객 식별

### 4. 유튜브 여론 분석
4단계 파이프라인으로 구성됩니다.

```
YouTube 댓글 수집 → 신뢰도 스코어링 → 감성 분석 → 키워드 추출
```

- **수집**: 키워드 기반 YouTube 동영상/댓글 수집 (YouTube Data API)
- **신뢰도 스코어링**: 광고성 댓글 필터링 (계정 신뢰도 + 언어 패턴 + 시간 이상 감지)
- **감성 분석**: KoELECTRA 로컬 모델로 긍정 / 부정 / 중립 분류 (배치 처리)
- **키워드 추출**: TF-IDF + 형태소 분석 기반 부정/긍정 키워드 랭킹
- 카테고리별 키워드 그룹핑 (발색 / 지속력 / 발림성 / 향 / 보습 등)
- AI 마케팅 인사이트 생성 (GPT)

### 5. 통합 마케팅 솔루션
- 고객 분석 데이터 + 유튜브 여론 데이터 교차 분석
- GPT 기반 통합 마케팅 솔루션 3가지 도출

### 6. 회원 관리
- 회원가입 / 로그인 / 로그아웃 / 회원탈퇴
- JWT 토큰 기반 인증
- 회원 탈퇴 시 업로드 파일, 분석 데이터, 여론 데이터 등 **전체 데이터 완전 삭제**
- 사용자별 완전한 데이터 격리

---

## 프로젝트 구조

```
.
├── CRM/                        # Django 프로젝트 설정
│   ├── settings.py
│   └── urls.py
├── accounts/                   # 인증 (로그인/로그아웃)
├── customers/                  # 고객 관리 앱
│   ├── api/                    # REST API (views, serializers, urls)
│   ├── services/
│   │   ├── analytics.py        # RFM 세그먼트, 대시보드 집계
│   │   ├── csv_importer.py     # CSV 파싱 및 고객 데이터 임포트
│   │   ├── recommender.py      # GPT 분석 기법 추천
│   │   ├── column_analyzer.py  # 컬럼 자동 분석
│   │   └── ai_scenarios.py     # AI 시나리오 생성
│   └── models.py               # Customer, CustomerSegment, PurchaseHistory, UploadedCSV 등
├── social/                     # 유튜브 여론 분석 앱
│   ├── youtube_collector.py    # YouTube API 댓글 수집
│   ├── trust_scorer.py         # 신뢰도 스코어링
│   ├── sentiment_analyzer.py   # KoELECTRA 감성 분석
│   ├── keyword_extractor.py    # TF-IDF 키워드 추출
│   ├── views.py                # API 뷰 (수집/분석 비동기 스레드 처리)
│   └── models.py               # ExternalComment, KeywordConfig
├── frontend/                   # Vue 3 SPA
│   └── src/
│       ├── views/              # 페이지 컴포넌트
│       ├── stores/             # Pinia 상태 관리
│       ├── api/                # Axios API 클라이언트
│       └── components/         # 공통 컴포넌트
├── templates/                  # Django 템플릿 (SPA 진입점)
├── media/                      # 업로드 파일 저장 디렉토리
├── requirements.txt
└── .env                        # 환경변수 (깃헙 미포함)
```

---

## 시작하기

### 사전 요구사항
- Python 3.10+
- Node.js 18+
- YouTube Data API v3 키
- OpenAI 호환 API 키

### 1. 저장소 클론

```bash
git clone <repo-url>
cd <project-dir>
```

### 2. 환경변수 설정

프로젝트 루트에 `.env` 파일을 생성합니다.

```env
SECRET_KEY=your-django-secret-key
YOUTUBE_API_KEY=your-youtube-data-api-key
api_key=your-openai-compatible-api-key
```

### 3. 백엔드 설정

```bash
# 가상환경 생성 및 활성화
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate  # macOS / Linux

# 패키지 설치
pip install -r requirements.txt

# 마이그레이션
python manage.py migrate

# 개발 서버 실행
python manage.py runserver
```

### 4. 프론트엔드 설정

```bash
cd frontend

# 패키지 설치
npm install

# 개발 서버 실행 (포트 5173)
npm run dev

# 또는 빌드 후 Django에서 서빙
npm run build
```

### 5. 접속

| 모드 | URL |
|------|-----|
| 프론트엔드 개발 서버 | http://localhost:5173 |
| Django + 빌드된 SPA | http://localhost:8000 |
| Django Admin | http://localhost:8000/admin |

---

## API 엔드포인트

### 인증 (`/api/v1/auth/`)
| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `login/` | JWT 토큰 발급 |
| POST | `register/` | 회원가입 |
| GET | `me/` | 현재 사용자 정보 |
| DELETE | `delete/` | 회원 탈퇴 (전체 데이터 삭제) |

### 고객 관리 (`/api/v1/`)
| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `uploads/csv/` | CSV 업로드 및 분석 |
| GET | `dashboard/` | 대시보드 KPI |
| GET | `segments/` | 세그먼트 분포 |
| GET | `customers/` | 고객 목록 |
| GET | `ai-recommend/` | GPT 분석 기법 추천 |

### 여론 분석 (`/api/social/`)
| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET/POST | `collect/` | 댓글 수집 시작 / 상태 조회 |
| GET/POST | `analyze/` | 감성 분석 시작 / 상태 조회 |
| GET | `trust-summary/` | 신뢰도 요약 |
| GET | `sentiment-summary/` | 감성 분포 |
| GET | `keywords/` | 키워드 랭킹 |
| GET | `insight/` | AI 마케팅 인사이트 |
| GET | `integrated-solution/` | 통합 마케팅 솔루션 |

---

## 여론 분석 파이프라인 사용법

1. **키워드 등록**: 여론 분석 페이지에서 수집할 키워드 추가 (예: `롬앤 틴트`, `롬앤 크림`)
2. **수집**: `▶ 수집 + 분석` 버튼 클릭 → YouTube 댓글 수집 + 신뢰도 스코어링 자동 실행
3. **분석**: `분석만 실행` 버튼 클릭 → 감성 분석(KoELECTRA) + 키워드 추출 순차 실행
   - 수집된 댓글 수에 따라 수 분 소요될 수 있습니다
4. **결과 확인**: 부정/긍정 키워드, 감성 분포, AI 인사이트 확인

> 최초 분석 실행 시 KoELECTRA 모델(약 700MB)이 자동 다운로드됩니다.

---

## 환경변수 설명

| 변수명 | 설명 |
|--------|------|
| `SECRET_KEY` | Django 시크릿 키 |
| `YOUTUBE_API_KEY` | YouTube Data API v3 키 |
| `api_key` | OpenAI 호환 API 키 (인사이트/솔루션 생성용) |

---

## 주요 의존성

```
Django 6.0.4
djangorestframework + simplejwt    # REST API + JWT 인증
transformers + torch               # KoELECTRA 감성 분석
scikit-learn                       # TF-IDF 키워드 추출
google-api-python-client           # YouTube Data API
openai                             # GPT 인사이트 생성
pandas                             # CSV 데이터 처리
python-dotenv                      # 환경변수 관리
```
