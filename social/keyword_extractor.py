import logging
import re
from collections import Counter, defaultdict
from social.models import ExternalComment

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────
# 형태소 분석기 로드
# ──────────────────────────────────────────────────────
try:
    from konlpy.tag import Okt
    okt = Okt()
    USE_KONLPY = True
except Exception:
    USE_KONLPY = False
    logger.warning("konlpy 미설치 - 규칙 기반 토크나이저 사용")

# ──────────────────────────────────────────────────────
# 불용어
# ──────────────────────────────────────────────────────
STOPWORDS = {
    '이', '그', '저', '것', '수', '등', '및', '더',
    '제', '때', '좀', '잘', '너무', '정말', '진짜',
    '이게', '그게', '근데', '그냥', '뭔가', '거의',
    '완전', '아직', '다시', '계속', '매우', '조금',
    '이거', '저거', '그거', '이런', '그런', '저런',
    '여기', '거기', '저기', '이제', '하지', '하면',
    '같아', '같은', '같이', '이랑', '이나',
    '제품', '사용', '구매', '사용감', '후기', '리뷰',
    '피부', '얼굴', '화장품', '브랜드', '가격', '구입',
    '배송', '포장', '추천', '처음', '생각', '느낌',
    '영상', '유튜브', '댓글', '구독', '좋아요',
    '언니', '오빠', '분들', '분이', '분한',
    '혹시', '저도', '저는', '저한테',
    '롬앤',
    '이상', '이하', '경우', '정도', '부분', '관련',
    '하나', '모두', '전부', '많이', '무슨', '어떤',
    '기존', '궁금해요', '버전', '신버전', '구버전',
    '당장', '제발', '아니', '근데요', '그래서',
    '왜냐', '그냥요', '어차피', '결국', '나중',
    '아무튼', '일단', '사실', '그래도',
}

# ──────────────────────────────────────────────────────
# 뷰티 제품 속성 키워드 사전
# (속성 카테고리별로 구조화 — 인사이트 그룹핑에 활용)
# ──────────────────────────────────────────────────────
BEAUTY_ATTRIBUTE_CATEGORIES = {
    '발색': {
        '발색', '색감', '색상', '컬러', '색깔', '발색력',
        '선명', '선명도', '맑은', '탁한', '진한', '연한',
    },
    '지속력': {
        '지속력', '지속', '유지력', '유지', '오래', '금방',
        '번짐', '번지', '지워짐', '지워지', '퇴색',
    },
    '발림성': {
        '발림성', '발림', '텍스처', '질감', '밀착', '밀착력',
        '뭉침', '뭉쳐', '가루', '들뜸', '들떠', '밀림',
        '부드러움', '부드럽', '촉촉', '건조', '무거움', '가벼움',
    },
    '향': {
        '향', '향기', '냄새', '향이', '향은', '향미',
    },
    '보습_성분': {
        '보습', '수분', '촉촉함', '윤기', '광택', '성분',
        '자극', '트러블', '민감', '각질',
    },
    '커버_마무리': {
        '커버력', '커버', '커버감', '마무리', '피니시',
        '매트', '글로시', '촉촉매트', '세미매트',
    },
    '패키지_용량': {
        '패키지', '용량', '케이스', '디자인', '뚜껑',
    },
    '가성비': {
        '가성비', '가심비', '값', '비싸', '저렴',
    },
}

# 역색인: 단어 → 카테고리 (빠른 조회용)
ATTR_TO_CATEGORY = {
    word: cat
    for cat, words in BEAUTY_ATTRIBUTE_CATEGORIES.items()
    for word in words
}

# 평탄화된 속성 사전 (기존 호환)
BEAUTY_ATTRIBUTES = {word for words in BEAUTY_ATTRIBUTE_CATEGORIES.values() for word in words}

# 제품 라인 사전 (속성과 분리 — 어떤 제품의 불만인지 추적용)
PRODUCT_LINE = {
    '무드크림', '글라스팅', '쥬시', '베러댄', '제로모공',
    '틴트', '립', '립스틱', '블러셔', '세럼', '토너',
}

# ──────────────────────────────────────────────────────
# 감성 표현 사전
# ──────────────────────────────────────────────────────
POSITIVE_EXPRESSIONS = {
    '좋아', '좋아요', '좋음', '최고', '완벽', '대박',
    '예쁘', '예뻐요', '예쁜', '이쁘', '이뻐요',
    '잘나와', '잘돼', '잘됨', '잘발려',
    '촉촉해', '촉촉함', '촉촉한',
    '발색좋', '발색예쁘', '발색이예쁘',
    '지속력좋', '오래가', '오래유지',
    '향좋', '향이좋', '냄새좋',
    '재구매', '재구매의사', '또살',
    '강추', '강력추천', '추천해요',
    '만족', '만족해', '만족스러워',
    '부드럽', '부드러워', '발림성좋',
}

NEGATIVE_EXPRESSIONS = {
    '별로', '실망', '아쉬워', '아쉬움', '아쉽',
    '뭉쳐', '뭉침', '들뜸', '들떠', '번짐', '번져',
    '밀림', '밀려', '건조해', '건조함', '무거워',
    '가루', '각질', '자극', '트러블',
    '지속력없어', '발색별로', '색감별로',
    '향이별로', '냄새별로',
    '환불', '비추', '후회', '낭비', '아깝다',
    '사지마', '비추천',
}

# ──────────────────────────────────────────────────────
# [추가] Bigram 허용 패턴
# "제품명 + 속성" 또는 "속성 + 감성" 조합만 의미 있는 Bigram으로 수집
# 예: "틴트_발색", "발색_별로", "무드크림_건조"
# ──────────────────────────────────────────────────────
def build_bigrams(token_list):
    """
    인접한 두 토큰이 (제품, 속성) 또는 (속성, 감성표현) 조합일 때만 Bigram 생성.
    단순 명사 나열 Bigram은 노이즈가 많아 의미 있는 쌍만 추출.
    """
    bigrams = []
    for i in range(len(token_list) - 1):
        a, b = token_list[i], token_list[i + 1]
        is_product_a = a in PRODUCT_LINE
        is_attr_a    = a in BEAUTY_ATTRIBUTES
        is_attr_b    = b in BEAUTY_ATTRIBUTES
        is_sentiment_b = b in POSITIVE_EXPRESSIONS or b in NEGATIVE_EXPRESSIONS

        # 패턴 1: 제품명 + 속성   예) 틴트_발색, 무드크림_건조
        if is_product_a and is_attr_b:
            bigrams.append(f"{a}_{b}")

        # 패턴 2: 속성 + 감성표현  예) 발색_별로, 지속력_없어
        elif is_attr_a and is_sentiment_b:
            bigrams.append(f"{a}_{b}")

        # 패턴 3: 제품명 + 감성표현 예) 틴트_실망, 글라스팅_재구매
        elif is_product_a and is_sentiment_b:
            bigrams.append(f"{a}_{b}")

    return bigrams


# ──────────────────────────────────────────────────────
# 토큰 추출
# ──────────────────────────────────────────────────────
def extract_tokens(text, mode='all', include_bigrams=True):
    """
    텍스트에서 토큰 추출.

    mode:
        'all'      - 전체 추출
        'positive' - 긍정 표현 + 뷰티 속성 위주
        'negative' - 부정 표현 + 뷰티 속성 위주

    include_bigrams:
        True이면 의미 있는 (제품+속성), (속성+감성) Bigram도 함께 반환.
        Bigram은 'A_B' 형태의 단일 토큰으로 포함됨.
    """
    tokens = []

    if USE_KONLPY:
        try:
            nouns = okt.nouns(text)
            tokens.extend([n for n in nouns if len(n) >= 2])
            morphs = okt.pos(text, norm=True, stem=True)
            for word, pos in morphs:
                if pos in ('Adjective', 'Verb') and len(word) >= 2:
                    tokens.append(word)
        except Exception:
            tokens = re.findall(r'[가-힣]{2,}', text)
    else:
        tokens = re.findall(r'[가-힣]{2,}', text)

    # 뷰티 속성·제품 사전 매칭 (공백 제거 후도 체크)
    text_no_space = text.replace(' ', '')
    for attr in BEAUTY_ATTRIBUTES | PRODUCT_LINE:
        if attr in text or attr in text_no_space:
            tokens.append(attr)

    # 감성 표현 매칭
    if mode in ('all', 'positive'):
        for expr in POSITIVE_EXPRESSIONS:
            if expr in text or expr in text_no_space:
                tokens.append(expr)

    if mode in ('all', 'negative'):
        for expr in NEGATIVE_EXPRESSIONS:
            if expr in text or expr in text_no_space:
                tokens.append(expr)

    # Bigram 생성 및 추가
    if include_bigrams:
        tokens.extend(build_bigrams(tokens))

    return tokens


def extract_nouns(text):
    return extract_tokens(text)


# ──────────────────────────────────────────────────────
# TF-IDF 계산
# ──────────────────────────────────────────────────────
def run_tfidf(documents, top_n=20, mode='all'):
    from sklearn.feature_extraction.text import TfidfVectorizer

    if len(documents) < 2:
        all_tokens = []
        for doc in documents:
            all_tokens.extend(extract_tokens(doc, mode=mode))
        counter = Counter(w for w in all_tokens if w not in STOPWORDS)
        return [
            {'word': w, 'score': cnt, 'count': cnt}
            for w, cnt in counter.most_common(top_n)
        ]

    tokenized = []
    for doc in documents:
        tokens   = extract_tokens(doc, mode=mode)
        filtered = [t for t in tokens if t not in STOPWORDS and len(t) >= 2]
        tokenized.append(' '.join(filtered))

    vectorizer = TfidfVectorizer(
        max_features = 500,   # Bigram 토큰 추가로 어휘 증가 → 여유 있게 상향
        min_df       = 1,     # 댓글 수가 적은 부정 집합에서도 키워드가 너무 적게 남지 않도록 완화
        max_df       = 0.85,
        sublinear_tf = True,
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(tokenized)
    except ValueError:
        return []

    feature_names = vectorizer.get_feature_names_out()
    mean_scores   = tfidf_matrix.mean(axis=0).A1
    top_indices   = mean_scores.argsort()[::-1][:top_n]

    word_counts = Counter()
    for doc in tokenized:
        word_counts.update(doc.split())

    return [
        {
            'word' : feature_names[i],
            'score': round(float(mean_scores[i]), 4),
            'count': word_counts.get(feature_names[i], 0),
        }
        for i in top_indices
        if mean_scores[i] > 0
    ]


# ──────────────────────────────────────────────────────
# [추가] 속성 카테고리별 그룹핑
# 키워드 목록을 받아 카테고리(발색/지속력/발림성 등)로 묶어 반환
# Claude API 프롬프트 컨텍스트 구성에 활용
# ──────────────────────────────────────────────────────
def group_keywords_by_category(keywords):
    """
    TF-IDF 키워드 결과를 속성 카테고리별로 그룹핑.

    입력: [{'word': '발색', 'score': 0.12, 'count': 9}, ...]
    출력: {
        '발색':    [{'word': '발색', 'count': 9}, {'word': '색감', 'count': 7}],
        '지속력':  [...],
        '기타':    [...]   ← 카테고리 미분류 키워드
    }
    """
    grouped = defaultdict(list)
    for kw in keywords:
        word = kw['word']
        # Bigram 토큰(A_B)이면 앞 단어 기준으로 카테고리 분류
        base_word = word.split('_')[0] if '_' in word else word
        category  = ATTR_TO_CATEGORY.get(base_word)
        if base_word in PRODUCT_LINE:
            category = '제품별'
        grouped[category or '기타'].append(kw)
    return dict(grouped)


# ──────────────────────────────────────────────────────
# [추가] 긍정/부정 공통 키워드 제거
# 양쪽에 모두 등장하는 단어는 감성 신호가 없는 일반 명사·속성일
# 가능성이 높으므로 (예: 제품명, 속성명) 양쪽 리스트에서 제외한다.
# ──────────────────────────────────────────────────────
def filter_common_keywords(negative_keywords, positive_keywords):
    neg_words = {kw['word'] for kw in negative_keywords}
    pos_words = {kw['word'] for kw in positive_keywords}
    common = neg_words & pos_words

    filtered_negative = [kw for kw in negative_keywords if kw['word'] not in common]
    filtered_positive = [kw for kw in positive_keywords if kw['word'] not in common]
    return filtered_negative, filtered_positive


# ──────────────────────────────────────────────────────
# [추가] 제품별 감성 분포 계산
# "어떤 제품에서 어떤 불만이 많은가"를 집계
# ──────────────────────────────────────────────────────
def _user_filter(qs, user):
    """인증된 유저의 레코드만 반환. 인증되지 않았으면 빈 결과(다른 계정 데이터 노출 방지)."""
    if user is not None and hasattr(user, 'is_authenticated') and user.is_authenticated:
        return qs.filter(user=user)
    return qs.none()


def get_product_sentiment_map(brand_name, user=None):
    result = {}

    for product in PRODUCT_LINE:
        pos_comments = _user_filter(ExternalComment.objects.filter(
            brand_name = brand_name,
            is_trusted = True,
            sentiment  = 'positive',
            comment_text__icontains = product,
        ), user)
        neg_comments = _user_filter(ExternalComment.objects.filter(
            brand_name = brand_name,
            is_trusted = True,
            sentiment  = 'negative',
            comment_text__icontains = product,
        ), user)

        if not pos_comments.exists() and not neg_comments.exists():
            continue

        def top_attrs(comments, mode):
            docs = list(comments.values_list('comment_text', flat=True))
            if not docs:
                return []
            kws = run_tfidf(docs, top_n=10, mode=mode)
            # Bigram 제외하고 속성 카테고리 소속 키워드만 반환
            return [
                kw['word'] for kw in kws
                if kw['word'] in BEAUTY_ATTRIBUTES
            ][:5]

        result[product] = {
            'positive'          : pos_comments.count(),
            'negative'          : neg_comments.count(),
            'top_complaint_attrs': top_attrs(neg_comments, 'negative'),
            'top_praise_attrs'  : top_attrs(pos_comments, 'positive'),
        }

    return result


# ──────────────────────────────────────────────────────
# 메인 파이프라인
# ──────────────────────────────────────────────────────
def run_keyword_extraction(brand_name='롬앤', top_n=60, user=None):
    """
    긍정/부정 댓글에서 각각 키워드 추출 후 DB 저장.
    brand_name 파라미터로 다른 브랜드에도 재사용 가능.

    반환값에 category_grouped 필드 추가:
    {
        'negative': {
            'keywords': [...],
            'category_grouped': {'발색': [...], '지속력': [...], ...}
        },
        'positive': { ... }
    }
    """
    print("=" * 50)
    print(f"TF-IDF 키워드 추출 시작 - [{brand_name}]")
    print("=" * 50)

    raw_keywords = {}
    comments_by_sentiment = {}

    for sentiment, mode, label in [
        ('negative', 'negative', '부정'),
        ('positive', 'positive', '긍정'),
    ]:
        comments = _user_filter(ExternalComment.objects.filter(
            brand_name = brand_name,
            is_trusted = True,
            sentiment  = sentiment,
        ), user)
        count = comments.count()
        print(f"\n[{label}] 댓글: {count}건")

        if count == 0:
            print(f"  -> {label} 댓글 없음, 스킵")
            continue

        documents = list(comments.values_list('comment_text', flat=True))
        raw_keywords[sentiment] = run_tfidf(documents, top_n=top_n, mode=mode)
        comments_by_sentiment[sentiment] = comments

    # 긍정/부정 양쪽에 공통으로 등장하는 키워드는 감성 신호가 없는
    # 일반 명사·속성일 가능성이 높으므로 제외
    if 'negative' in raw_keywords and 'positive' in raw_keywords:
        raw_keywords['negative'], raw_keywords['positive'] = filter_common_keywords(
            raw_keywords['negative'], raw_keywords['positive']
        )

    results = {}

    for sentiment, mode, label in [
        ('negative', 'negative', '부정'),
        ('positive', 'positive', '긍정'),
    ]:
        if sentiment not in raw_keywords:
            continue

        keywords = raw_keywords[sentiment]
        comments = comments_by_sentiment[sentiment]

        # 카테고리 그룹핑
        grouped = group_keywords_by_category(keywords)

        print(f"\n[{label}] 상위 키워드 {len(keywords)}개 (카테고리별):")
        for cat, kws in grouped.items():
            top_words = ', '.join(f"{k['word']}({k['count']})" for k in kws[:3])
            print(f"    [{cat}] {top_words}")

        # 각 댓글에 키워드 저장
        keyword_words = [kw['word'] for kw in keywords]
        updated = 0
        for comment in comments:
            tokens  = set(extract_tokens(comment.comment_text, mode=mode))
            matched = [w for w in keyword_words if w in tokens]
            if matched:
                comment.keywords = matched
                comment.save(update_fields=['keywords'])
                updated += 1

        print(f"  키워드 저장: {updated}건")
        results[sentiment] = {
            'keywords'        : keywords,
            'category_grouped': grouped,
        }

    print(f"\n[완료] 키워드 추출 완료 - [{brand_name}]")
    return results


# ──────────────────────────────────────────────────────
# 키워드 랭킹 조회 (API용)
# ──────────────────────────────────────────────────────
def get_top_keywords(top_n=60, sentiment='negative', brand_name='롬앤', user=None):
    """
    sentiment: 'negative' | 'positive' | 'all'

    반환값에 category 필드 추가:
    [{'word': '발색', 'count': 9, 'rank': 1, 'category': '발색'}, ...]
    Bigram 토큰은 'bigram' 카테고리로 표시.
    """
    qs = _user_filter(ExternalComment.objects.filter(
        brand_name = brand_name,
        is_trusted = True,
    ).exclude(keywords=[]), user)

    if sentiment != 'all':
        qs = qs.filter(sentiment=sentiment)

    counter = Counter()
    for comment in qs:
        if isinstance(comment.keywords, list):
            counter.update(comment.keywords)

    result = []
    for i, (word, cnt) in enumerate(counter.most_common(top_n)):
        if '_' in word:
            category = 'bigram'
        else:
            base = word.split('_')[0]
            category = ATTR_TO_CATEGORY.get(base, '기타')
        result.append({
            'word'    : word,
            'count'   : cnt,
            'rank'    : i + 1,
            'category': category,
        })

    return result


# ──────────────────────────────────────────────────────
# [추가] Claude API 프롬프트용 컨텍스트 빌더
# 분석 결과를 Claude에게 넘길 구조화된 텍스트로 변환
# ──────────────────────────────────────────────────────
def build_claude_context(brand_name='롬앤', sample_size=20, user=None):
    """
    Claude API 마케팅 추천 호출 시 사용할 컨텍스트 문자열 생성.

    포함 내용:
    1. 부정/긍정 키워드 카테고리 요약
    2. 제품별 감성 분포
    3. 부정 댓글 원문 샘플 (최대 sample_size건)

    사용 예:
        context = build_claude_context('롬앤')
        prompt  = f"{context}\n\n위 데이터를 바탕으로 마케팅 액션 3가지를 추천해줘."
    """
    lines = [f"=== [{brand_name}] 유튜브 여론 분석 요약 ===\n"]

    # 1. 키워드 카테고리 요약
    raw_keywords = {}
    for sentiment_val, mode in [('negative', 'negative'), ('positive', 'positive')]:
        comments = _user_filter(ExternalComment.objects.filter(
            brand_name=brand_name, is_trusted=True, sentiment=sentiment_val
        ), user)
        docs = list(comments.values_list('comment_text', flat=True))
        if docs:
            raw_keywords[sentiment_val] = run_tfidf(docs, top_n=60, mode=mode)

    # 긍정/부정 양쪽에 공통으로 등장하는 키워드는 감성 신호가 없는
    # 일반 명사·속성일 가능성이 높으므로 제외
    if 'negative' in raw_keywords and 'positive' in raw_keywords:
        raw_keywords['negative'], raw_keywords['positive'] = filter_common_keywords(
            raw_keywords['negative'], raw_keywords['positive']
        )

    for sentiment_label, sentiment_val in [('부정', 'negative'), ('긍정', 'positive')]:
        if sentiment_val not in raw_keywords:
            continue
        keywords = raw_keywords[sentiment_val]
        grouped  = group_keywords_by_category(keywords)

        lines.append(f"[{sentiment_label} 키워드 - 카테고리별]")
        for cat, kws in grouped.items():
            top3 = ', '.join(f"{k['word']}({k['count']}회)" for k in kws[:3])
            lines.append(f"  {cat}: {top3}")
        lines.append("")

    # 2. 제품별 감성 분포
    product_map = get_product_sentiment_map(brand_name, user=user)
    if product_map:
        lines.append("[제품별 감성 분포]")
        for product, data in product_map.items():
            complaints = ', '.join(data['top_complaint_attrs']) or '없음'
            praises    = ', '.join(data['top_praise_attrs'])    or '없음'
            lines.append(
                f"  {product}: 긍정 {data['positive']}건 / 부정 {data['negative']}건 "
                f"| 주요 불만 속성: {complaints} | 주요 만족 속성: {praises}"
            )
        lines.append("")

    # 3. 부정 댓글 원문 샘플
    neg_samples = _user_filter(ExternalComment.objects.filter(
        brand_name=brand_name, is_trusted=True, sentiment='negative'
    ), user).order_by('?')[:sample_size]

    if neg_samples.exists():
        lines.append(f"[부정 댓글 원문 샘플 - {neg_samples.count()}건]")
        for i, c in enumerate(neg_samples, 1):
            lines.append(f"  {i}. {c.comment_text[:120]}")
        lines.append("")

    return '\n'.join(lines)