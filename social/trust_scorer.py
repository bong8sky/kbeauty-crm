import re
import logging
from collections import Counter
from datetime import datetime, timezone, timedelta
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from django.conf import settings
from social.models import ExternalComment

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────
# 언어 패턴 — 광고성 문구 사전
# ──────────────────────────────────────────────────────
AD_PATTERNS = [
    # 직접 광고 표현
    r'협찬', r'광고', r'제공받', r'무료로\s*받', r'협업',
    r'체험단', r'서포터즈', r'앰배서더',

    # 링크 유도
    r'http[s]?://', r'bit\.ly', r'링크\s*클릭', r'프로필\s*링크',
    r'바이오\s*링크', r'클릭하면', r'클릭해보',

    # 과도한 반복 이모지 (3개 이상 연속)
    r'[❤️💕✨🌟⭐]{3,}',

    # 가격·할인 유도
    r'\d+%\s*할인', r'최저가', r'공동구매', r'공구',
    r'쿠폰\s*코드', r'할인\s*코드',

    # 계정 태그 유도
    r'팔로우', r'구독', r'좋아요\s*눌러',

    # 극단적 긍정 (자연스럽지 않은)
    r'인생\s*제품', r'무조건\s*사세요', r'지금\s*당장\s*구매',
    r'강추강추', r'완전\s*대박',
]

# 컴파일 (성능)
COMPILED_AD_PATTERNS = [re.compile(p) for p in AD_PATTERNS]


# 스팸 반복 표현 (동일 문장 반복)
def has_repeated_phrases(text, min_len=6, threshold=2):
    """
    6글자 이상의 부분 문자열이 threshold 회 이상 반복되면 스팸
    예) "이 제품 진짜 좋아요 이 제품 진짜 좋아요" → 스팸
    """
    words = text.split()
    if len(words) < 4:
        return False

    # 연속 2단어 조합 빈도 체크
    bigrams = [' '.join(words[i:i+2]) for i in range(len(words)-1)]
    counter = Counter(bigrams)
    return any(cnt >= threshold for cnt in counter.values())


# ──────────────────────────────────────────────────────
# 시간 이상 감지 — 같은 영상의 댓글 시간대 분석
# ──────────────────────────────────────────────────────
def get_hourly_distribution(video_id):
    """
    특정 영상의 시간대별 댓글 분포 계산
    반환: { 0: 3, 1: 0, ..., 23: 45 } 형태
    """
    from django.db.models import Count
    from django.db.models.functions import ExtractHour

    dist = (
        ExternalComment.objects
        .filter(video_id=video_id)
        .exclude(published_at=None)
        .annotate(hour=ExtractHour('published_at'))
        .values('hour')
        .annotate(count=Count('id'))
    )
    result = {i: 0 for i in range(24)}
    for row in dist:
        result[row['hour']] = row['count']
    return result


def detect_time_anomaly(published_at, video_id):
    """
    댓글 게시 시각이 해당 영상의 시간대 분포에서 이상한지 판단
    반환: 이상 점수 (0 = 정상, 1 = 약한 이상, 2 = 강한 이상)
    """
    if not published_at:
        return 0

    hour = published_at.hour
    dist = get_hourly_distribution(video_id)
    total = sum(dist.values())

    if total < 10:
        return 0   # 데이터 부족 → 판단 보류

    # 해당 시간대 비율
    hour_count = dist.get(hour, 0)
    hour_ratio = hour_count / total if total else 0

    # 전체 평균 대비 쏠림 감지
    avg_ratio = 1 / 24
    if hour_ratio > avg_ratio * 5:   # 평균의 5배 = 강한 이상
        return 2
    if hour_ratio > avg_ratio * 3:   # 평균의 3배 = 약한 이상
        return 1
    return 0


def detect_burst(published_at, video_id, window_minutes=10, threshold=20):
    """
    특정 시간 window 내 댓글이 threshold 건 이상이면 급증으로 판단
    (마케팅 업체가 단시간에 댓글을 쏟아붓는 패턴 감지)
    """
    if not published_at:
        return False

    window_start = published_at - timedelta(minutes=window_minutes)
    window_end   = published_at + timedelta(minutes=window_minutes)

    count = ExternalComment.objects.filter(
        video_id          = video_id,
        published_at__gte = window_start,
        published_at__lte = window_end,
    ).count()

    return count >= threshold


# ──────────────────────────────────────────────────────
# 계정 신뢰도 — YouTube API로 채널 정보 조회
# ──────────────────────────────────────────────────────
_channel_cache = {}   # API 호출 최소화용 캐시


def get_youtube_client():
    api_key = settings.YOUTUBE_API_KEY
    if not api_key:
        raise ValueError("YOUTUBE_API_KEY가 .env에 없습니다.")
    return build('youtube', 'v3', developerKey=api_key)


def get_channel_info(youtube, channel_id):
    """
    채널 정보 조회 (구독자 수, 가입일, 총 영상 수)
    캐시 적용으로 동일 채널 중복 호출 방지
    """
    if not channel_id:
        return None
    if channel_id in _channel_cache:
        return _channel_cache[channel_id]

    try:
        resp = youtube.channels().list(
            id   = channel_id,
            part = 'statistics,snippet',
        ).execute()

        items = resp.get('items', [])
        if not items:
            return None

        item = items[0]
        info = {
            'subscriber_count': int(
                item['statistics'].get('subscriberCount', 0)
            ),
            'video_count': int(
                item['statistics'].get('videoCount', 0)
            ),
            'published_at': item['snippet'].get('publishedAt', ''),
        }
        _channel_cache[channel_id] = info
        return info

    except HttpError:
        return None


def score_account(channel_info, comment_text):
    """
    계정 신뢰도 점수 계산 (0~40점)

    기준:
    - 채널 가입일 (오래될수록 신뢰)    : 0~15점
    - 구독자 수 (적당히 있을수록 신뢰) : 0~15점
    - 채널 활동성 (영상 있으면 신뢰)   : 0~10점
    """
    if not channel_info:
        return 10   # 채널 정보 없으면 기본 10점 (불이익 없음)

    score = 0

    # ── 가입일 점수 (0~15점) ──
    published = channel_info.get('published_at', '')
    if published:
        try:
            joined = datetime.fromisoformat(
                published.replace('Z', '+00:00')
            )
            days_old = (
                datetime.now(timezone.utc) - joined
            ).days

            if days_old >= 365 * 3:   score += 15   # 3년 이상
            elif days_old >= 365:     score += 10   # 1~3년
            elif days_old >= 180:     score +=  6   # 6개월~1년
            elif days_old >= 30:      score +=  3   # 1~6개월
            else:                     score +=  0   # 신규 (30일 미만)
        except Exception:
            score += 5

    # ── 구독자 수 점수 (0~15점) ──
    subs = channel_info.get('subscriber_count', 0)
    if subs >= 10000:     score += 15   # 1만+
    elif subs >= 1000:    score += 12   # 1천~1만
    elif subs >= 100:     score +=  8   # 100~1천
    elif subs >= 10:      score +=  4   # 10~100
    elif subs > 0:        score +=  2   # 1~10
    else:                 score +=  0   # 구독자 없음

    # ── 채널 활동성 (0~10점) ──
    videos = channel_info.get('video_count', 0)
    if videos >= 50:    score += 10
    elif videos >= 10:  score +=  7
    elif videos >= 3:   score +=  4
    elif videos >= 1:   score +=  2
    else:               score +=  0

    return min(score, 40)


# ──────────────────────────────────────────────────────
# 시간 이상 감지 점수 (0~30점)
# ──────────────────────────────────────────────────────
def score_time_pattern(comment):
    """
    시간 이상 감지 점수 (높을수록 신뢰 = 이상 없음)
    정상이면 30점 만점에서 시작, 이상 감지 시 차감
    """
    score = 30

    # 시간대 이상
    anomaly = detect_time_anomaly(
        comment.published_at, comment.video_id
    )
    if anomaly == 2:    score -= 20   # 강한 이상
    elif anomaly == 1:  score -= 10   # 약한 이상

    # 급증 감지
    is_burst = detect_burst(
        comment.published_at, comment.video_id
    )
    if is_burst:
        score -= 15

    return max(score, 0)


# ──────────────────────────────────────────────────────
# 언어 패턴 점수 (0~30점)
# ──────────────────────────────────────────────────────
def score_language_pattern(text):
    """
    언어 패턴 점수 (높을수록 신뢰 = 광고성 없음)
    정상이면 만점, 의심 패턴 감지 시 차감
    """
    score = 30

    if not text or len(text.strip()) == 0:
        return 0

    # 너무 짧은 댓글 (의미 없는 스팸)
    if len(text.strip()) < 5:
        return 5

    # 광고 패턴 매칭
    ad_hits = sum(
        1 for pattern in COMPILED_AD_PATTERNS
        if pattern.search(text)
    )
    score -= min(ad_hits * 8, 24)   # 패턴 1개당 8점 차감, 최대 24점

    # 반복 문구
    if has_repeated_phrases(text):
        score -= 10

    # 특수문자 과다 (전체의 30% 이상)
    special_chars = re.findall(r'[^\w\s가-힣]', text)
    if len(text) > 0:
        special_ratio = len(special_chars) / len(text)
        if special_ratio > 0.3:
            score -= 8

    # 전체 대문자 또는 전체 영어 (한국어 뷰티 댓글에서 비자연스러움)
    korean_chars = re.findall(r'[가-힣]', text)
    if len(text) > 10 and len(korean_chars) == 0:
        score -= 5

    return max(score, 0)


# ──────────────────────────────────────────────────────
# 최종 신뢰도 점수 계산
# ──────────────────────────────────────────────────────
def calculate_trust_score(comment, youtube=None):
    """
    댓글 1건의 신뢰도 점수 계산

    반환:
    {
        'trust_account'      : 0~40,
        'trust_time_pattern' : 0~30,
        'trust_language'     : 0~30,
        'trust_score'        : 0~100,
        'is_trusted'         : bool (>=40이면 True)
    }
    """
    # 1. 계정 신뢰도
    channel_info = None
    author_ch_id = getattr(comment, 'author_channel_id', '')
    if youtube and author_ch_id:
        channel_info = get_channel_info(youtube, author_ch_id)

    account_score = score_account(channel_info, comment.comment_text)

    # 2. 시간 이상 감지
    time_score    = score_time_pattern(comment)

    # 3. 언어 패턴
    lang_score    = score_language_pattern(comment.comment_text)

    total         = account_score + time_score + lang_score

    return {
        'trust_account'      : account_score,
        'trust_time_pattern' : time_score,
        'trust_language'     : lang_score,
        'trust_score'        : total,
        'is_trusted'         : total >= 40,
    }


# ──────────────────────────────────────────────────────
# 배치 실행 — 롬앤 댓글 전체 스코어링
# ──────────────────────────────────────────────────────
def run_scoring(use_youtube_api=False, user_id=None):
    """
    롬앤 신뢰도 점수가 없는 댓글 스코어링

    use_youtube_api: True면 채널 정보 API 호출 (할당량 소모)
    user_id: 특정 유저 댓글만 스코어링 (None이면 전체)
    """
    youtube = None
    if use_youtube_api:
        youtube = get_youtube_client()

    qs = ExternalComment.objects.filter(brand_name='롬앤', trust_score=0)
    if user_id is not None:
        qs = qs.filter(user_id=user_id)
    total = qs.count()

    trusted = 0
    noisy   = 0

    print(f"[*] 롬앤 신뢰도 스코어링 시작 - {total}건")

    BATCH = 200
    for i in range(0, total, BATCH):
        batch   = list(qs[i:i+BATCH])
        updates = []

        for comment in batch:
            result = calculate_trust_score(comment, youtube)

            comment.trust_account      = result['trust_account']
            comment.trust_time_pattern = result['trust_time_pattern']
            comment.trust_language     = result['trust_language']
            comment.trust_score        = result['trust_score']
            comment.is_trusted         = result['is_trusted']
            updates.append(comment)

            if result['is_trusted']:
                trusted += 1
            else:
                noisy   += 1

        # bulk_update로 한 번에 저장
        ExternalComment.objects.bulk_update(
            updates,
            fields=[
                'trust_account', 'trust_time_pattern',
                'trust_language', 'trust_score', 'is_trusted'
            ],
            batch_size=200,
        )

        print(f"  {min(i+BATCH, total)}/{total}건 처리 완료...")

    noise_rate = round(noisy / total * 100, 1) if total else 0
    print(f"\n[OK] 스코어링 완료")
    print(f"   신뢰 댓글 : {trusted}건 ({100 - noise_rate}%)")
    print(f"   의심 댓글 : {noisy}건  ({noise_rate}%)")
    print(f"   -> 감성 분석 대상: {trusted}건")

    return trusted, noisy