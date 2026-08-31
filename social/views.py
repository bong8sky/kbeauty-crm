import os
import threading
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count
from social.models import ExternalComment, KeywordConfig
from social.keyword_extractor import get_top_keywords


class TrustSummaryView(APIView):
    def get(self, request):
        brand = '롬앤'
        qs    = ExternalComment.objects.filter(brand_name=brand, user=request.user)
        total   = qs.count()
        trusted = qs.filter(is_trusted=True).count()
        noisy   = total - trusted
        return Response({
            'total'     : total,
            'trusted'   : trusted,
            'noisy'     : noisy,
            'noise_rate': round(noisy / total * 100, 1) if total else 0,
        })


class SentimentSummaryView(APIView):
    def get(self, request):
        brand = '롬앤'
        dist = (
            ExternalComment.objects
            .filter(brand_name=brand, is_trusted=True, user=request.user)
            .exclude(sentiment=None)
            .values('sentiment')
            .annotate(count=Count('id'))
        )
        result = {'positive': 0, 'negative': 0, 'neutral': 0}
        for row in dist:
            result[row['sentiment']] = row['count']
        total = sum(result.values())
        return Response({
            'positive'    : result['positive'],
            'negative'    : result['negative'],
            'neutral'     : result['neutral'],
            'total'       : total,
            'positive_pct': round(result['positive'] / total * 100, 1) if total else 0,
            'negative_pct': round(result['negative'] / total * 100, 1) if total else 0,
            'neutral_pct' : round(result['neutral']  / total * 100, 1) if total else 0,
        })


class KeywordRankingView(APIView):
    def get(self, request):
        top_n     = int(request.query_params.get('top_n', 60))
        sentiment = request.query_params.get('sentiment', 'negative')
        keywords  = get_top_keywords(top_n=top_n, sentiment=sentiment, user=request.user)
        return Response({
            'brand'         : '롬앤',
            'keywords'      : keywords,
            'wordcloud_data': [
                {'name': kw['word'], 'value': kw['count']}
                for kw in keywords
            ],
        })


class KeywordConfigView(APIView):
    def get(self, request):
        keywords = KeywordConfig.objects.filter(
            brand_name='롬앤', user=request.user
        ).order_by('created_at')
        return Response([
            {'id': kw.id, 'keyword': kw.keyword, 'is_active': kw.is_active}
            for kw in keywords
        ])

    def post(self, request):
        keyword = request.data.get('keyword', '').strip()
        if not keyword:
            return Response({'error': '키워드를 입력해주세요.'}, status=status.HTTP_400_BAD_REQUEST)
        if KeywordConfig.objects.filter(brand_name='롬앤', keyword=keyword, user=request.user).exists():
            return Response({'error': '이미 등록된 키워드입니다.'}, status=status.HTTP_400_BAD_REQUEST)
        kw = KeywordConfig.objects.create(
            brand_name='롬앤', keyword=keyword, is_active=True, user=request.user
        )
        return Response({'id': kw.id, 'keyword': kw.keyword, 'is_active': kw.is_active}, status=status.HTTP_201_CREATED)


class KeywordConfigDetailView(APIView):
    def delete(self, request, pk):
        try:
            kw = KeywordConfig.objects.get(id=pk, brand_name='롬앤', user=request.user)
            kw.delete()
            return Response({'message': '삭제 완료'})
        except KeywordConfig.DoesNotExist:
            return Response({'error': '키워드를 찾을 수 없습니다.'}, status=status.HTTP_404_NOT_FOUND)


# 수집 상태는 per-user dict로 관리
_collect_status: dict = {}
_analyze_status: dict = {}


def _get_collect_status(user_id):
    return _collect_status.get(user_id, {'running': False, 'message': '대기 중', 'new': 0})


def _get_analyze_status(user_id):
    return _analyze_status.get(user_id, {'running': False, 'message': '대기 중'})


def _run_collect_thread(max_videos, max_pages, user_id):
    _collect_status[user_id] = {'running': True, 'message': '수집 중...', 'new': 0}
    _analyze_status[user_id] = {'running': True, 'message': '대기 중'}
    try:
        from django.contrib.auth import get_user_model
        from social.youtube_collector import run_collection
        from social.trust_scorer import run_scoring
        from social.sentiment_analyzer import run_sentiment_analysis
        from social.keyword_extractor import run_keyword_extraction

        # 1단계: 유튜브 수집
        total_new = run_collection(max_videos=max_videos, max_pages=max_pages, user_id=user_id)

        # 2단계: 신뢰도 스코어링
        _collect_status[user_id]['message'] = f'수집 완료: 신규 {total_new}건 | 신뢰도 점수 계산 중...'
        run_scoring(user_id=user_id)
        _collect_status[user_id] = {'running': False, 'message': f'수집 완료: 신규 {total_new}건', 'new': total_new}

        # 3단계: 감성 분석
        _analyze_status[user_id] = {'running': True, 'message': '감성 분석 중...'}
        run_sentiment_analysis(user_id=user_id)

        # 4단계: 키워드 추출
        _analyze_status[user_id] = {'running': True, 'message': '키워드 추출 중...'}
        user = get_user_model().objects.get(pk=user_id)
        run_keyword_extraction(brand_name='롬앤', user=user)

        _analyze_status[user_id] = {'running': False, 'message': '분석 완료'}
    except Exception as e:
        _collect_status[user_id] = {'running': False, 'message': f'오류: {str(e)}', 'new': 0}
        _analyze_status[user_id] = {'running': False, 'message': f'오류: {str(e)}'}


class CollectView(APIView):
    def get(self, request):
        return Response(_get_collect_status(request.user.pk))

    def post(self, request):
        uid = request.user.pk
        if _get_collect_status(uid)['running']:
            return Response({'error': '이미 수집이 진행 중입니다.'}, status=status.HTTP_400_BAD_REQUEST)
        if not KeywordConfig.objects.filter(brand_name='롬앤', is_active=True, user=request.user).exists():
            return Response({'error': '활성화된 키워드가 없습니다. 키워드를 먼저 추가해주세요.'}, status=status.HTTP_400_BAD_REQUEST)
        max_videos = int(request.data.get('max_videos', 5))
        max_pages  = int(request.data.get('max_pages', 3))
        threading.Thread(target=_run_collect_thread, args=(max_videos, max_pages, uid), daemon=True).start()
        return Response({'message': '수집 시작됨'})


class ProductSentimentMapView(APIView):
    def get(self, request):
        from social.keyword_extractor import get_product_sentiment_map
        data = get_product_sentiment_map('롬앤', user=request.user)
        return Response(data)


def _run_analyze_thread(user_id):
    _analyze_status[user_id] = {'running': True, 'message': '분석 중...'}
    try:
        from django.contrib.auth import get_user_model
        from social.trust_scorer import run_scoring
        from social.sentiment_analyzer import run_sentiment_analysis
        from social.keyword_extractor import run_keyword_extraction

        user = get_user_model().objects.get(pk=user_id)

        # 1단계: 미스코어 댓글 신뢰도 계산
        _analyze_status[user_id]['message'] = '신뢰도 점수 계산 중...'
        run_scoring(user_id=user_id)

        # 2단계: 감성 분석 (positive / negative / neutral)
        _analyze_status[user_id]['message'] = '감성 분석 중...'
        run_sentiment_analysis(user_id=user_id)

        # 3단계: 키워드 추출
        _analyze_status[user_id]['message'] = '키워드 추출 중...'
        run_keyword_extraction(brand_name='롬앤', user=user)

        _analyze_status[user_id] = {'running': False, 'message': '분석 완료'}
    except Exception as e:
        _analyze_status[user_id] = {'running': False, 'message': f'오류: {str(e)}'}


class AnalyzeView(APIView):
    def get(self, request):
        return Response(_get_analyze_status(request.user.pk))

    def post(self, request):
        uid = request.user.pk
        if _get_analyze_status(uid)['running']:
            return Response({'error': '이미 분석이 진행 중입니다.'}, status=status.HTTP_400_BAD_REQUEST)
        threading.Thread(target=_run_analyze_thread, args=(uid,), daemon=True).start()
        return Response({'message': '분석 시작됨'})


class InsightView(APIView):
    def get(self, request):
        from social.keyword_extractor import build_claude_context
        import openai

        context = build_claude_context('롬앤', user=request.user)
        prompt = f"""{context}

위 유튜브 여론 분석 데이터를 바탕으로, 마케팅팀이 즉시 실행할 수 있는 인사이트를 3가지 도출해주세요.

[출력 형식 - 반드시 아래 형식만 사용]

1. 제목: (한 줄 제목)
   근거: (데이터 기반 근거 1~2문장)
   액션: (마케팅 팀이 실행할 수 있는 구체적 행동 1가지)

2. 제목: ...
   근거: ...
   액션: ...

3. 제목: ...
   근거: ...
   액션: ...
"""
        try:
            client = openai.OpenAI(
                api_key=os.getenv('api_key'),
                base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
            )
            resp = client.chat.completions.create(
                model="gpt-5.4",
                max_completion_tokens=3000,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.choices[0].message.content
        except Exception as e:
            return Response({'error': f'GPT 호출 실패: {str(e)}'}, status=status.HTTP_502_BAD_GATEWAY)

        return Response({'insights': text, 'brand': '롬앤'})


class ResetDataView(APIView):
    def delete(self, request):
        deleted, _ = ExternalComment.objects.filter(user=request.user).delete()
        return Response({'message': f'초기화 완료: {deleted}건 삭제'})


class IntegratedSolutionView(APIView):
    def get(self, request):
        from social.keyword_extractor import build_claude_context
        from customers.services.analytics import build_segment_payload, build_ai_recommend_payload
        import openai

        user = request.user

        try:
            seg_data = build_segment_payload(user=user)
            ai_data  = build_ai_recommend_payload(user=user)
        except Exception:
            seg_data = {'segments': [], 'skin_dist': [], 'total': 0}
            ai_data  = {'recommendation': ''}

        total  = seg_data.get('total', 0)
        segs   = seg_data.get('segments', [])
        skins  = seg_data.get('skin_dist', [])
        ai_rec = (ai_data.get('recommendation') or '').strip()

        clines = ["=== 고객 분석 데이터 ===", f"전체 고객: {total}명"]
        if segs:
            clines.append("\n[RFM 세그먼트 분포]")
            for s in segs:
                clines.append(f"  {s['lab']}: {s['n']}명")
        if skins:
            clines.append("\n[피부 타입 분포]")
            for sk in skins:
                clines.append(f"  {sk['lab']}: {sk['n']}명")
        if ai_rec:
            clines.append(f"\n[AI 고객 데이터 분석 결과]\n{ai_rec[:800]}")
        customer_ctx = '\n'.join(clines)

        opinion_ctx = build_claude_context('롬앤', user=user)

        # RFM 세그먼트별로 1개씩 맞춤 솔루션을 생성하도록 출력 형식을 동적으로 구성
        seg_labels = [s['lab'] for s in segs if s.get('n', 0) > 0] or ['전체 고객']

        example_blocks = []
        for i, lab in enumerate(seg_labels, start=1):
            example_blocks.append(
                f"""{i}. 솔루션명: ({lab} 세그먼트를 위한 구체적인 액션 중심 제목)
   대상세그먼트: {lab}
   고객근거: ({lab} 세그먼트의 고객 분석에서 확인된 패턴 또는 수치)
   여론근거: (유튜브 여론 분석에서 확인된 키워드/패턴 중 {lab} 세그먼트와 연관된 내용)
   교차인사이트: (두 데이터를 연결한 핵심 발견사항 1~2문장)
   제안액션: ({lab} 세그먼트에 즉시 실행 가능한 구체적 마케팅 또는 신제품 기획 액션)
   예상효과: (기대되는 비즈니스 임팩트)"""
            )
        examples_text = "\n\n".join(example_blocks)

        prompt = f"""{customer_ctx}

{opinion_ctx}

위 두 데이터(고객 분석 + 유튜브 여론 분석)를 교차 분석하여, 아래 RFM 세그먼트 각각에 맞춤화된 통합 마케팅 솔루션을 정확히 {len(seg_labels)}개 도출해주세요.
대상 세그먼트 목록: {', '.join(seg_labels)}

규칙:
- 세그먼트당 정확히 1개의 솔루션만 작성하세요 (총 {len(seg_labels)}개, 누락·중복 금지).
- 각 솔루션은 반드시 해당 세그먼트의 고객 데이터와 여론 데이터를 모두 근거로 활용하세요.
- "대상세그먼트" 필드에는 위 목록의 세그먼트명을 한 글자도 바꾸지 말고 정확히 그대로 적으세요.

[출력 형식 - 반드시 아래 형식만 사용]

{examples_text}
"""

        try:
            client = openai.OpenAI(
                api_key=os.getenv('api_key'),
                base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
            )
            resp = client.chat.completions.create(
                model="gpt-5.4",
                max_completion_tokens=16000,
                messages=[{"role": "user", "content": prompt}],
            )
            solutions_text = resp.choices[0].message.content or ''
            if not solutions_text.strip():
                return Response({'error': 'AI가 빈 응답을 반환했습니다. 잠시 후 다시 시도해주세요.'}, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as e:
            return Response({'error': f'GPT 호출 실패: {str(e)}'}, status=status.HTTP_502_BAD_GATEWAY)

        return Response({
            'solutions': solutions_text,
            'customer_summary': {
                'total'    : total,
                'segments' : segs,
                'skin_dist': skins,
                'has_ai_rec': bool(ai_rec),
            },
            'opinion_summary': {'brand': '롬앤'},
        })
