# import os
# import time
# import logging
# from datetime import datetime, timezone
# from googleapiclient.discovery import build
# from googleapiclient.errors import HttpError
# from django.conf import settings
# from social.models import ExternalComment

# logger = logging.getLogger(__name__)

# # # ── 브랜드별 검색 키워드 설정 ──────────────────────────
# # BRAND_KEYWORDS = {
# #     '롬앤': [
# #         '롬앤 무드크림',
# #         '롬앤 글라스팅 틴트',
# #         '롬앤 쥬시 틴트',
# #         '롬앤 신제품',
# #          # 추가 키워드 — 새로운 영상 풀 확보
# #         '롬앤 립스틱',
# #         '롬앤 틴트 추천',
# #         '롬앤 듀이 틴트',
# #         '롬앤 베러댄 팔레트',
# #         '롬앤 제로 벨벳',
# #         '롬앤 리뷰',
# #         '롬앤 haul',
# #         '롬앤 신상',
# #         '롬앤 color',
# #         '롬앤 뉴컬러',
# #     ],
# # }

# # ──────────────────────────────────────────────────────
# # YouTube API 클라이언트 초기화
# # ──────────────────────────────────────────────────────
# def get_youtube_client():
#     api_key = settings.YOUTUBE_API_KEY
#     if not api_key:
#         raise ValueError("YOUTUBE_API_KEY가 .env에 없습니다.")
#     return build('youtube', 'v3', developerKey=api_key)

# # ──────────────────────────────────────────────────────
# # STEP 1: 키워드로 영상 검색
# # ──────────────────────────────────────────────────────
# def search_videos(youtube, keyword, max_results=10):
#     """
#     키워드로 유튜브 영상 검색 → video_id 리스트 반환
#     max_results: 검색 결과 수 (최대 50)
#     """
#     try:
#         response = youtube.search().list(
#             q=keyword,
#             part='id,snippet',
#             type='video',
#             maxResults=max_results,
#             order='relevance',          # 관련도순
#             relevanceLanguage='ko',     # 한국어 우선
#             regionCode='KR',
#         ).execute()

#         videos = []
#         for item in response.get('items', []):
#             if item['id']['kind'] == 'youtube#video':
#                 videos.append({
#                     'video_id'   : item['id']['videoId'],
#                     'title'      : item['snippet']['title'],
#                     'channel'    : item['snippet']['channelTitle'],
#                     'published'  : item['snippet']['publishedAt'],
#                 })

#         print(f"  [{keyword}] 영상 {len(videos)}개 발견")
#         return videos

#     except HttpError as e:
#         logger.error(f"영상 검색 실패 [{keyword}]: {e}")
#         return []

# # ──────────────────────────────────────────────────────
# # STEP 2: 영상 댓글 수집
# # ──────────────────────────────────────────────────────
# def collect_comments(youtube, video_id, video_title,
#                      brand_name, max_pages=3):
#     """
#     단일 영상의 댓글 수집
#     max_pages: 페이지당 100건, 3페이지 = 최대 300건
#     """
#     comments    = []
#     page_token  = None
#     page_count  = 0

#     while page_count < max_pages:
#         try:
#             params = {
#                 'videoId'    : video_id,
#                 'part'       : 'id,snippet',
#                 'maxResults' : 100,              # 페이지당 최대
#                 'order'      : 'relevance',      # 인기 댓글 우선
#                 'textFormat' : 'plainText',
#             }
#             if page_token:
#                 params['pageToken'] = page_token

#             response = youtube.commentThreads().list(**params).execute()

#         except HttpError as e:
#             # 댓글 비활성화된 영상
#             if e.resp.status == 403:
#                 print(f"    댓글 비활성화: {video_title[:30]}...")
#             else:
#                 logger.error(f"댓글 수집 오류 [{video_id}]: {e}")
#             break

#         for item in response.get('items', []):
#             top = item['snippet']['topLevelComment']['snippet']

#             comments.append({
#                 'comment_id'   : item['id'],
#                 'video_id'     : video_id,
#                 'brand_name'   : brand_name,
#                 'comment_text' : top['textDisplay'],
#                 'author_name'  : top['authorDisplayName'],
#                 'like_count'   : top.get('likeCount', 0),
#                 'published_at' : top['publishedAt'],

#                 # 신뢰도 스코어링에 필요한 계정 정보
#                 'author_channel_id' : top.get('authorChannelId', {})
#                                          .get('value', ''),
#             })

#         # 다음 페이지 토큰
#         page_token = response.get('nextPageToken')
#         page_count += 1

#         if not page_token:
#             break

#         # API 호출 간격 (할당량 보호)
#         time.sleep(0.3)

#     return comments

# # ──────────────────────────────────────────────────────
# # STEP 3: DB 저장
# # ──────────────────────────────────────────────────────
# def save_comments(comments):
#     """
#     ExternalComment 테이블에 upsert
#     comment_id unique 제약으로 중복 방지
#     """
#     new_count  = 0
#     skip_count = 0

#     for c in comments:
#         # 날짜 파싱
#         try:
#             published = datetime.fromisoformat(
#                 c['published_at'].replace('Z', '+00:00')
#             )
#         except Exception:
#             published = None

#         # 이미 수집된 댓글이면 스킵
#         if ExternalComment.objects.filter(
#             comment_id=c['comment_id']
#         ).exists():
#             skip_count += 1
#             continue

#         ExternalComment.objects.create(
#             platform     = 'youtube',
#             brand_name   = c['brand_name'],
#             video_id     = c['video_id'],
#             comment_id   = c['comment_id'],
#             comment_text = c['comment_text'],
#             author_name  = c['author_name'],
#             like_count   = c['like_count'],
#             published_at = published,
#             # 신뢰도 스코어는 별도 단계에서 계산
#             trust_score  = 0,
#             is_trusted   = False,
#         )
#         new_count += 1

#     return new_count, skip_count

# # ──────────────────────────────────────────────────────
# # 메인 수집 파이프라인
# # ──────────────────────────────────────────────────────
# # def run_collection(max_videos=5, max_pages=3):
# #     """
# #     롬앤 단일 브랜드 수집 파이프라인 실행

# #     max_videos: 키워드당 검색할 영상 수
# #     max_pages : 영상당 댓글 페이지 수 (1페이지 = 100건)
# #     """
# #     youtube    = get_youtube_client()
# #     brand      = '롬앤'
# #     keywords   = BRAND_KEYWORDS[brand]
# #     total_new  = 0
# #     total_skip = 0

# #     print("=" * 50)
# #     print(f"유튜브 댓글 수집 시작 - 브랜드: [{brand}]")
# #     print("=" * 50)

# #     print(f"\n▶ [{brand}] 키워드 {len(keywords)}개 처리 중...")

# #     collected_video_ids = set()   # 키워드 중복 영상 방지

# #     for keyword in keywords:
# #         print(f"\n  키워드: '{keyword}'")

# #         # 1. 영상 검색
# #         videos = search_videos(
# #             youtube, keyword, max_results=max_videos
# #         )

# #         for video in videos:
# #             vid = video['video_id']

# #             # 이미 처리한 영상 스킵
# #             if vid in collected_video_ids:
# #                 continue
# #             collected_video_ids.add(vid)

# #             print(f"  → 수집: {video['title'][:40]}...")

# #             # 2. 댓글 수집
# #             comments = collect_comments(
# #                 youtube,
# #                 video_id    = vid,
# #                 video_title = video['title'],
# #                 brand_name  = brand,
# #                 max_pages   = max_pages,
# #             )
# #             print(f"    댓글 {len(comments)}건 수집")

# #             # 3. DB 저장
# #             new, skip = save_comments(comments)
# #             total_new  += new
# #             total_skip += skip
# #             print(f"    신규 {new}건 저장 / {skip}건 스킵(중복)")

# #         # 키워드 간 딜레이 (할당량 보호)
# #         time.sleep(1)

# #     print("\n" + "=" * 50)
# #     print(f"✅ 수집 완료")
# #     print(f"   총 신규 저장: {total_new}건")
# #     print(f"   중복 스킵  : {total_skip}건")
# #     print(f"   DB 전체 댓글: {ExternalComment.objects.count()}건")
# #     print("=" * 50)

# #     return total_new


# # 키워드 수집 수정

# def run_collection(max_videos=5, max_pages=3):
#     brand    = '롬앤'

#     # 하드코딩 대신 DB에서 키워드 읽어오기
#     from social.models import KeywordConfig
#     keywords = list(
#         KeywordConfig.objects
#         .filter(brand_name=brand, is_active=True)
#         .values_list('keyword', flat=True)
#     )

#     if not keywords:
#         print("⚠ 활성화된 키워드 없음 — KeywordConfig 확인하세요")
#         return 0



# 전체 수정본
import os
import time
import logging
from datetime import datetime, timezone
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from django.conf import settings
from social.models import ExternalComment

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────
# YouTube API 클라이언트 초기화
# ──────────────────────────────────────────────────────
def get_youtube_client():
    api_key = settings.YOUTUBE_API_KEY
    if not api_key:
        raise ValueError("YOUTUBE_API_KEY가 .env에 없습니다.")
    return build('youtube', 'v3', developerKey=api_key)


# ──────────────────────────────────────────────────────
# STEP 1: 키워드로 영상 검색
# ──────────────────────────────────────────────────────
def search_videos(youtube, keyword, max_results=10):
    """
    키워드로 유튜브 영상 검색 → video_id 리스트 반환
    max_results: 검색 결과 수 (최대 50)
    """
    try:
        response = youtube.search().list(
            q=keyword,
            part='id,snippet',
            type='video',
            maxResults=max_results,
            order='relevance',        # 관련도순
            relevanceLanguage='ko',   # 한국어 우선
            regionCode='KR',
        ).execute()

        videos = []
        for item in response.get('items', []):
            if item['id']['kind'] == 'youtube#video':
                videos.append({
                    'video_id' : item['id']['videoId'],
                    'title'    : item['snippet']['title'],
                    'channel'  : item['snippet']['channelTitle'],
                    'published': item['snippet']['publishedAt'],
                })

        print(f"  [{keyword}] 영상 {len(videos)}개 발견")
        return videos

    except HttpError as e:
        logger.error(f"영상 검색 실패 [{keyword}]: {e}")
        return []


# ──────────────────────────────────────────────────────
# STEP 2: 영상 댓글 수집
# ──────────────────────────────────────────────────────
def collect_comments(youtube, video_id, video_title,
                     brand_name, max_pages=3):
    """
    단일 영상의 댓글 수집
    max_pages: 페이지당 100건, 3페이지 = 최대 300건
    """
    comments   = []
    page_token = None
    page_count = 0

    while page_count < max_pages:
        try:
            params = {
                'videoId'   : video_id,
                'part'      : 'id,snippet',
                'maxResults': 100,
                'order'     : 'relevance',
                'textFormat': 'plainText',
            }
            if page_token:
                params['pageToken'] = page_token

            response = youtube.commentThreads().list(**params).execute()

        except HttpError as e:
            if e.resp.status == 403:
                print(f"    댓글 비활성화: {video_title[:30]}...")
            else:
                logger.error(f"댓글 수집 오류 [{video_id}]: {e}")
            break

        for item in response.get('items', []):
            top = item['snippet']['topLevelComment']['snippet']

            comments.append({
                'comment_id'       : item['id'],
                'video_id'         : video_id,
                'brand_name'       : brand_name,
                'comment_text'     : top['textDisplay'],
                'author_name'      : top['authorDisplayName'],
                'like_count'       : top.get('likeCount', 0),
                'published_at'     : top['publishedAt'],
                'author_channel_id': top.get('authorChannelId', {})
                                        .get('value', ''),
            })

        page_token = response.get('nextPageToken')
        page_count += 1

        if not page_token:
            break

        time.sleep(0.3)

    return comments


# ──────────────────────────────────────────────────────
# STEP 3: DB 저장
# ──────────────────────────────────────────────────────
def save_comments(comments, user_id=None):
    """
    ExternalComment 테이블에 upsert
    unique_together(user, comment_id)로 중복 방지
    """
    from django.contrib.auth import get_user_model
    user = get_user_model().objects.filter(pk=user_id).first() if user_id else None

    new_count  = 0
    skip_count = 0

    for c in comments:
        try:
            published = datetime.fromisoformat(
                c['published_at'].replace('Z', '+00:00')
            )
        except Exception:
            published = None

        if ExternalComment.objects.filter(
            comment_id=c['comment_id'], user=user
        ).exists():
            skip_count += 1
            continue

        ExternalComment.objects.create(
            user         = user,
            platform     = 'youtube',
            brand_name   = c['brand_name'],
            video_id     = c['video_id'],
            comment_id   = c['comment_id'],
            comment_text = c['comment_text'],
            author_name  = c['author_name'],
            like_count   = c['like_count'],
            published_at = published,
            trust_score  = 0,
            is_trusted   = False,
        )
        new_count += 1

    return new_count, skip_count


# ──────────────────────────────────────────────────────
# 메인 수집 파이프라인 — DB 키워드 기반
# ──────────────────────────────────────────────────────
def run_collection(max_videos=5, max_pages=3, user_id=None):
    """
    롬앤 단일 브랜드 수집 파이프라인 실행
    키워드는 하드코딩 대신 KeywordConfig DB에서 읽어옴

    max_videos: 키워드당 검색할 영상 수
    max_pages : 영상당 댓글 페이지 수 (1페이지 = 100건)
    user_id   : 수집 요청한 유저 PK (None이면 공유 데이터)
    """
    from social.models import KeywordConfig

    brand   = '롬앤'
    youtube = get_youtube_client()

    # DB에서 활성화된 키워드 읽어오기 (user_id가 있으면 해당 유저 키워드만)
    kw_qs = KeywordConfig.objects.filter(brand_name=brand, is_active=True)
    if user_id:
        kw_qs = kw_qs.filter(user_id=user_id)
    keywords = list(kw_qs.values_list('keyword', flat=True))

    if not keywords:
        print("⚠ 활성화된 키워드 없음 - KeywordConfig를 확인하세요")
        return 0

    total_new  = 0
    total_skip = 0

    print("=" * 50)
    print(f"유튜브 댓글 수집 시작 - 브랜드: [{brand}]")
    print(f"키워드 {len(keywords)}개 (DB 기반)")
    print("=" * 50)

    collected_video_ids = set()   # 키워드 중복 영상 방지

    for keyword in keywords:
        print(f"\n  키워드: '{keyword}'")

        # 1. 영상 검색
        videos = search_videos(
            youtube, keyword, max_results=max_videos
        )

        for video in videos:
            vid = video['video_id']

            # 이미 처리한 영상 스킵
            if vid in collected_video_ids:
                continue
            collected_video_ids.add(vid)

            print(f"  → 수집: {video['title'][:40]}...")

            # 2. 댓글 수집
            comments = collect_comments(
                youtube,
                video_id    = vid,
                video_title = video['title'],
                brand_name  = brand,
                max_pages   = max_pages,
            )
            print(f"    댓글 {len(comments)}건 수집")

            # 3. DB 저장
            new, skip = save_comments(comments, user_id=user_id)
            total_new  += new
            total_skip += skip
            print(f"    신규 {new}건 저장 / {skip}건 스킵(중복)")

        # 키워드 간 딜레이 (할당량 보호)
        time.sleep(1)

    print("\n" + "=" * 50)
    print(f"✅ 수집 완료")
    print(f"   총 신규 저장: {total_new}건")
    print(f"   중복 스킵  : {total_skip}건")
    print(f"   DB 전체 댓글: {ExternalComment.objects.count()}건")
    print("=" * 50)

    return total_new