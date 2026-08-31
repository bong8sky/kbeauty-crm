import re
import logging
from social.models import ExternalComment

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────
# 모델 로드 — 한국어 고객 리뷰 기반 감성 분석
#
# 선택 모델: WhitePeak/bert-base-cased-Korean-sentiment
#   - bert-base-multilingual-cased 기반 파인튜닝
#   - 한국어 고객 리뷰 데이터로 학습
#   - positive / negative 2분류
#   - 모델 크기 약 700MB, 최초 실행 시 자동 다운로드
#
# 이전 모델들의 문제:
#   - snunlp/KR-FinBert-SC : 금융 텍스트 특화 → 97% 중립
#   - alsgyu/..            : 레이블이 LABEL_0/1/2 형태 → 매핑 오류 → 100% 중립
# ──────────────────────────────────────────────────────
_pipeline = None   # 전역 캐시 — 최초 1회만 로드

MODEL_NAME = 'Jinuuuu/KoELECTRA_fine_tunning_emotion'


def get_pipeline():
    """
    감성 분석 파이프라인 로드 (최초 1회만 실행)
    두 번째 호출부터는 캐시된 파이프라인 반환
    """
    global _pipeline
    if _pipeline is not None:
        return _pipeline

    from transformers import pipeline

    kwargs = dict(
        task      = 'text-classification',
        model     = MODEL_NAME,
        tokenizer = MODEL_NAME,
        top_k     = None,    # 전체 레이블 확률 반환
        truncation= True,
        max_length= 512,
    )

    print("[*] 감성 분석 모델 로딩 중... (최초 1회, 약 30초 소요)")
    try:
        _pipeline = pipeline(**kwargs)
    except Exception as e:
        # Hub 접속이 일시적으로 안 될 때, 이미 로컬에 캐시된 모델이 있으면 그걸로 재시도
        # (최초 다운로드 이후에는 인터넷 연결 없이도 동작해야 함)
        logger.warning(f"모델 온라인 로드 실패, 로컬 캐시로 재시도: {e}")
        try:
            _pipeline = pipeline(**kwargs, local_files_only=True)
        except Exception as e2:
            logger.error(f"모델 로드 실패(캐시 재시도 포함): {e2}")
            raise RuntimeError(
                f"감성 분석 모델 로드 실패: {e2}\n"
                "→ huggingface.co 접속 가능 여부를 확인하거나, "
                "transformers/torch가 설치되어 있는지 확인하세요."
            ) from e2

    print("[OK] 모델 로드 완료")
    return _pipeline


# ──────────────────────────────────────────────────────
# 레이블 정규화
#
# WhitePeak 모델 출력 레이블: 'positive' | 'negative'
# neutral 없음 → confidence 0.6 미만이면 neutral로 처리
# ──────────────────────────────────────────────────────

LABEL_MAP = {
    # Jinuuuu/KoELECTRA_fine_tunning_emotion 실제 출력 레이블
    # (id2label: angry/anxious/embarrassed/happy/heartache/sad)
    # 6감정 → 긍정/부정/중립 3분류로 매핑
    'angry'      : 'negative',   # 분노
    'sad'        : 'negative',   # 슬픔
    'heartache'  : 'negative',   # 상처
    'anxious'    : 'negative',   # 불안
    'embarrassed': 'neutral',    # 당황
    'happy'      : 'positive',   # 행복
}


CONFIDENCE_THRESHOLD = 0.5


def normalize_label(raw_label, score):
    """
    레이블 + 확신도 → 최종 감성 결정
    확신도가 낮으면 neutral로 처리
    """
    label = LABEL_MAP.get(raw_label, None)

    if label is None:
        # 알 수 없는 레이블 → 로그 남기고 neutral
        logger.warning(f"알 수 없는 레이블: {raw_label} → neutral 처리")
        return 'neutral'

    # 확신도가 낮으면 neutral
    if score < CONFIDENCE_THRESHOLD:
        return 'neutral'

    return label


# ──────────────────────────────────────────────────────
# 전처리 — 이모지·특수문자 제거
# ──────────────────────────────────────────────────────
def preprocess(text):
    """
    감성 분석 전 텍스트 정제
    - 이모지 제거: 모델이 이모지를 노이즈로 처리해 오분류 유발
      예) "너무 예뻐요🤍🤍" → 이모지 제거 후 positive 정상 분류
    - 말줄임표 정리: "기대.." → "기대" (부정 문장 패턴 오인 방지)
      예) "베어쥬시오 완젼 기대..🧡" → 이모지+말줄임표 제거 → positive
    - 특수문자 제거: 한글·영문·숫자·기본 문장부호만 남김
    - 연속 공백 정리
    """
    # 말줄임표 (2개 이상 연속 마침표) 제거 — 부정 문장 패턴 오인 방지
    text = re.sub(r'\.{2,}', ' ', text)
    # 한글, 영문, 숫자, 기본 문장부호만 남기고 이모지·특수문자 제거
    text = re.sub(r'[^\w\s가-힣a-zA-Z0-9.,!?]', ' ', text)
    # 연속 공백 정리
    text = re.sub(r'\s+', ' ', text).strip()
    return text


# ──────────────────────────────────────────────────────
# 뷰티·제품 관련 키워드 — 부정 필터링 기준
#
# negative로 판정됐을 때 이 키워드가 하나라도 있어야
# 최종 negative 확정. 없으면 neutral로 하향.
#
# 목적: 영상 칭찬, 유튜버 언급 등 제품과 무관한 부정 제외
# 예) "영상이 너무 예뻐요" → negative 판정 → 뷰티 키워드 없음 → neutral
# 예) "발림성이 별로예요"  → negative 판정 → "발림성" 포함    → negative 확정
# ──────────────────────────────────────────────────────
BEAUTY_KEYWORDS = {
    # 제품 속성
    '발림성', '지속력', '밀착력', '텍스처', '발색', '색감', '보습',
    '향', '향기', '냄새', '뭉침', '들뜸', '번짐', '퍼짐', '밀림',
    '건조', '촉촉', '가루', '각질', '무거움', '가벼움', '흡수',
    '커버', '트러블', '자극', '민감', '성분', '용량', '가격',
    # 제품 카테고리
    '틴트', '립', '크림', '세럼', '토너', '선크림', '파운데이션',
    '쿠션', '블러셔', '아이섀도', '마스카라', '아이라이너', '컨실러',
    '프라이머', '스킨', '로션', '에센스', '미스트', '클렌징',
    # 롬앤 제품명
    '무드크림', '글라스팅', '쥬시', '베러댄', '제로', '모공',
    '블러', '누드', '코랄', '핑크',
    # 구매·사용 관련
    '구매', '재구매', '사용', '발라', '바르면', '쓰면', '써봤',
    '구입', '후기', '비추', '환불', '교환',
    # 리뉴얼·변경 관련 (롬앤 이슈)
    '리뉴얼', '구버전', '신버전', '바뀜', '달라짐', '변경',
}


def is_beauty_related(text):
    """
    텍스트에 뷰티·제품 관련 키워드가 포함됐는지 확인
    negative 판정 시 최종 확정 여부를 결정하는 필터
    """
    return any(kw in text for kw in BEAUTY_KEYWORDS)


# ──────────────────────────────────────────────────────
# STEP 1: 단일 텍스트 감성 분석
# ──────────────────────────────────────────────────────
def analyze_sentiment(text):
    """
    텍스트 1건 → 감성 분석
    반환: {
        'sentiment'  : 'positive' | 'negative' | 'neutral',
        'confidence' : 0.0 ~ 1.0,
        'raw_label'  : 모델 원본 레이블 (디버깅용)
    }
    """
    original = text               # 키워드 필터용 원본 보존
    text = preprocess(text)       # 이모지·특수문자 제거
    if not text:
        return None

    text = text[:800]

    try:
        pipe    = get_pipeline()
        results = pipe(text)[0]   # top_k=None → 전체 레이블 리스트

        # 가장 높은 확률의 레이블 선택
        best      = max(results, key=lambda x: x['score'])
        raw_label = best['label']
        score     = round(best['score'], 4)
        sentiment = normalize_label(raw_label, score)

        # negative 판정 시 뷰티·제품 관련 키워드 필터 적용
        # 제품과 무관한 부정(영상 칭찬 오분류 등)을 neutral로 하향
        if sentiment == 'negative' and not is_beauty_related(original):
            sentiment = 'neutral'

        return {
            'sentiment' : sentiment,
            'confidence': score,
            'raw_label' : raw_label,   # 디버깅용
        }

    except Exception as e:
        logger.error(f"감성 분석 실패: {e}")
        return None


# ──────────────────────────────────────────────────────
# STEP 2: 배치 감성 분석 — 롬앤 단일 브랜드
# ──────────────────────────────────────────────────────
def run_sentiment_analysis(limit=None, user_id=None):
    """
    롬앤 신뢰 댓글 감성 분석 실행 (배치 처리)

    limit  : 최대 처리 건수 (None = 전체)
    user_id: 특정 유저 댓글만 처리 (None이면 전체)
    """
    brand = '롬앤'

    qs = ExternalComment.objects.filter(
        brand_name = brand,
        is_trusted = True,
        sentiment  = None,
    )
    if user_id is not None:
        qs = qs.filter(user_id=user_id)

    total = qs.count()
    if limit:
        total = min(total, limit)
        all_comments = list(qs[:limit])
    else:
        all_comments = list(qs)

    processed = 0
    errors    = 0
    results   = {'positive': 0, 'negative': 0, 'neutral': 0}

    print("=" * 50)
    print(f"[*] [{brand}] 감성 분석 시작 - 대상: {total}건")
    print("=" * 50)

    if total == 0:
        print("  -> 분석 대상 없음")
        print("  * run_scoring 이 완료됐는지 확인하세요.")
        return results

    pipe = get_pipeline()

    BATCH = 32
    for i in range(0, total, BATCH):
        batch     = all_comments[i:i + BATCH]
        originals = [c.comment_text for c in batch]
        cleaned   = [preprocess(t)[:800] for t in originals]

        valid_pairs = [
            (c, orig, text)
            for c, orig, text in zip(batch, originals, cleaned)
            if text
        ]
        errors += len(batch) - len(valid_pairs)

        if not valid_pairs:
            continue

        valid_comments  = [p[0] for p in valid_pairs]
        valid_originals = [p[1] for p in valid_pairs]
        valid_texts     = [p[2] for p in valid_pairs]

        try:
            batch_output = pipe(valid_texts)
            updates = []
            for comment, original, result_list in zip(valid_comments, valid_originals, batch_output):
                best      = max(result_list, key=lambda x: x['score'])
                sentiment = normalize_label(best['label'], best['score'])
                if sentiment == 'negative' and not is_beauty_related(original):
                    sentiment = 'neutral'
                comment.sentiment            = sentiment
                comment.sentiment_confidence = round(best['score'], 4)
                results[sentiment] += 1
                processed += 1
                updates.append(comment)

            ExternalComment.objects.bulk_update(
                updates,
                ['sentiment', 'sentiment_confidence'],
                batch_size=BATCH,
            )
        except Exception as e:
            logger.error(f"배치 감성 분석 오류 (offset={i}): {e}")
            errors += len(valid_pairs)

        done = i + BATCH
        if done % 160 < BATCH or done >= total:
            print(f"  {min(done, total)}/{total}건 완료...")

    print(f"\n[OK] 감성 분석 완료")
    print(f"   처리 완료 : {processed}건")
    print(f"   긍정      : {results['positive']}건 ({_pct(results['positive'], processed)}%)")
    print(f"   부정      : {results['negative']}건 ({_pct(results['negative'], processed)}%)")
    print(f"   중립      : {results['neutral']}건 ({_pct(results['neutral'], processed)}%)")
    if errors:
        print(f"   오류 스킵  : {errors}건")

    return results


def _pct(n, total):
    return round(n / total * 100, 1) if total else 0


# ──────────────────────────────────────────────────────
# STEP 3: 레이블 진단 (문제 발생 시 확인용)
# ──────────────────────────────────────────────────────
def diagnose_labels(sample_texts=None):
    """
    모델이 실제로 어떤 레이블을 출력하는지 확인
    모델 교체 후 반드시 먼저 실행 권장

    사용법:
    python manage.py shell
    >>> from social.sentiment_analyzer import diagnose_labels
    >>> diagnose_labels()
    """
    if sample_texts is None:
        sample_texts = [
            "발림성이 너무 별로예요 완전 실망했어요",
            "진짜 너무 좋아요 대박이에요",
            "그냥 평범한 것 같아요",
            "무드크림 텍스처가 무겁고 뭉쳐요",
            "색감이 예쁘고 지속력도 좋아요",
        ]

    pipe = get_pipeline()
    print("\n[레이블 진단]")
    print("-" * 50)
    for text in sample_texts:
        results  = pipe(text)[0]
        best     = max(results, key=lambda x: x['score'])
        final    = normalize_label(best['label'], best['score'])
        print(f"입력  : {text[:30]}")
        print(f"원본  : {best['label']} ({best['score']:.3f})")
        print(f"최종  : {final}")
        print(f"전체  : {results}")
        print()


# ──────────────────────────────────────────────────────
# STEP 4: 감성 분포 확인 (shell 확인용)
# ──────────────────────────────────────────────────────
def check_sentiment_distribution():
    from django.db.models import Count, Avg

    brand = '롬앤'
    dist = (
        ExternalComment.objects
        .filter(brand_name=brand, is_trusted=True)
        .exclude(sentiment=None)
        .values('sentiment')
        .annotate(count=Count('id'))
        .order_by('sentiment')
    )

    total = sum(row['count'] for row in dist)
    print(f"\n[{brand}] 감성 분포 (신뢰 댓글 기준)")
    print("-" * 35)
    for row in dist:
        print(f"  {row['sentiment']:10s}: {row['count']:4d}건 ({_pct(row['count'], total)}%)")
    print(f"  {'합계':10s}: {total:4d}건")

    avg = ExternalComment.objects.filter(
        brand_name=brand, is_trusted=True
    ).exclude(sentiment=None).aggregate(avg=Avg('sentiment_confidence'))
    print(f"\n  평균 확신도: {round(avg['avg'] or 0, 3)}")