from django.contrib.auth import authenticate
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken


@method_decorator(csrf_exempt, name='dispatch')
class CSRFExemptAPIView(APIView):
    """Vue(axios)에서 JWT API 호출 시 CSRF 403 방지."""
    pass

from customers.models import Customer, UploadedCSV
from customers.services.analytics import (
    build_ai_scenario_dashboard_payload,
    build_ai_recommend_payload,
    build_bi_dashboard_payload,
    build_customer_detail,
    build_dashboard_payload,
    build_opinion_payload,
    build_segment_payload,
)
from customers.services.column_analyzer import recommend_analyses
from customers.services.csv_analyzer import extract_csv_meta
from customers.services.csv_importer import import_csv_to_db
from customers.services.recommender import recommend_with_gpt
from customers.services.ai_scenarios import filter_passing_scenarios, parse_recommendation_scenarios

from .serializers import (
    CustomerListSerializer,
    RegisterSerializer,
    UploadedCSVSerializer,
    UserSerializer,
)


class LoginAPIView(CSRFExemptAPIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")
        user = authenticate(request, username=username, password=password)
        if not user:
            return Response({"detail": "아이디 또는 비밀번호가 올바르지 않습니다."}, status=status.HTTP_401_UNAUTHORIZED)
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            }
        )


class RegisterAPIView(CSRFExemptAPIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class MeAPIView(CSRFExemptAPIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class DeleteAccountAPIView(CSRFExemptAPIView):
    def delete(self, request):
        user = request.user
        # CASCADE 전에 실제 파일을 먼저 삭제
        for upload in UploadedCSV.objects.filter(user=user):
            if upload.file.name:
                upload.file.delete(save=False)
        user.delete()
        return Response({"detail": "계정이 삭제되었습니다."}, status=status.HTTP_200_OK)


class CSVUploadAPIView(CSRFExemptAPIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        csv_file = request.FILES.get("csv_file")
        if not csv_file:
            return Response({"detail": "csv_file이 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            uploaded = UploadedCSV.objects.create(
                user=request.user,
                file=csv_file,
                original_name=csv_file.name,
            )
            meta, df = extract_csv_meta(uploaded.file.path)
            rule_recs = recommend_analyses(meta)

            recommendation = ""
            try:
                recommendation = recommend_with_gpt(meta)
            except Exception as gpt_err:
                recommendation = f"(GPT 추천 생략: {gpt_err})"

            uploaded.column_meta = {
                **meta,
                "rule_recommendations": rule_recs,
            }
            uploaded.recommendation = recommendation
            uploaded.save()

            import_stats = import_csv_to_db(uploaded, df)

            # Stage 2: 품질 검증 — 후보 중 ≥85% 통과 시나리오만 추출 (최대 5회 재시도)
            initial = parse_recommendation_scenarios(recommendation, rule_recs)
            valid = filter_passing_scenarios(
                uploaded, initial,
                {**meta, "rule_recommendations": rule_recs},
                max_retries=5,
            )
            meta_with_valid = dict(uploaded.column_meta)
            meta_with_valid["valid_scenarios"] = valid
            uploaded.column_meta = meta_with_valid
            uploaded.save(update_fields=["column_meta"])

            return Response(
                {
                    "upload": UploadedCSVSerializer(uploaded).data,
                    "meta": meta,
                    "rule_recommendations": rule_recs,
                    "recommendation": recommendation,
                    "import_stats": import_stats,
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class UploadListAPIView(CSRFExemptAPIView):
    def get(self, request):
        qs = UploadedCSV.objects.filter(user=request.user).order_by("-uploaded_at")[:20]
        return Response(UploadedCSVSerializer(qs, many=True).data)


class DashboardAPIView(CSRFExemptAPIView):
    def get(self, request):
        return Response(build_dashboard_payload(user=request.user))


class SegmentAPIView(CSRFExemptAPIView):
    def get(self, request):
        return Response(build_segment_payload(user=request.user))


class CustomerDetailAPIView(CSRFExemptAPIView):
    def get(self, request, pk=None):
        data = build_customer_detail(customer_id=pk, user=request.user)
        if not data:
            return Response({"detail": "고객 데이터가 없습니다. CSV를 먼저 업로드하세요."}, status=status.HTTP_404_NOT_FOUND)
        return Response(data)


class CustomerListAPIView(CSRFExemptAPIView):
    def get(self, request):
        qs = Customer.objects.filter(user=request.user).select_related("segment").order_by("-id")
        return Response(CustomerListSerializer(qs, many=True).data)


class OpinionAPIView(CSRFExemptAPIView):
    def get(self, request):
        return Response(build_opinion_payload(user=request.user))


class AIRecommendAPIView(CSRFExemptAPIView):
    def get(self, request):
        return Response(build_ai_recommend_payload(user=request.user))


class AIRecommendRegenerateAPIView(CSRFExemptAPIView):
    def post(self, request):
        upload = UploadedCSV.objects.filter(user=request.user, is_active=True).order_by('-uploaded_at').first()
        if not upload:
            return Response({"detail": "업로드된 CSV가 없습니다."}, status=status.HTTP_404_NOT_FOUND)
        meta = upload.column_meta or {}
        if not meta:
            return Response({"detail": "컬럼 메타 정보가 없습니다."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            recommendation = recommend_with_gpt(meta)
        except Exception as exc:
            return Response({"detail": f"GPT 추천 실패: {exc}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        upload.recommendation = recommendation
        upload.scenario_dashboard_cache = {}  # 캐시 초기화
        upload.save(update_fields=["recommendation", "scenario_dashboard_cache"])

        # Stage 2: 품질 검증 (최대 5회 재시도)
        initial = parse_recommendation_scenarios(recommendation, meta.get("rule_recommendations", []))
        valid = filter_passing_scenarios(upload, initial, meta, max_retries=5)
        meta_with_valid = dict(meta)
        meta_with_valid["valid_scenarios"] = valid
        upload.column_meta = meta_with_valid
        upload.save(update_fields=["column_meta"])

        return Response(build_ai_recommend_payload(user=request.user))


class AIRecommendScenarioDashboardAPIView(CSRFExemptAPIView):
    def get(self, request, scenario_id):
        payload = build_ai_scenario_dashboard_payload(scenario_id, user=request.user)
        if payload.get("detail"):
            return Response(payload, status=status.HTTP_404_NOT_FOUND)
        return Response(payload)


class BIDashboardAPIView(CSRFExemptAPIView):
    def get(self, request):
        return Response(build_bi_dashboard_payload(user=request.user))
