from django.urls import path

from .views import (
    AIRecommendAPIView,
    AIRecommendRegenerateAPIView,
    AIRecommendScenarioDashboardAPIView,
    BIDashboardAPIView,
    CSVUploadAPIView,
    CustomerDetailAPIView,
    CustomerListAPIView,
    DashboardAPIView,
    DeleteAccountAPIView,
    LoginAPIView,
    MeAPIView,
    OpinionAPIView,
    RegisterAPIView,
    SegmentAPIView,
    UploadListAPIView,
)

urlpatterns = [
    path("auth/login/", LoginAPIView.as_view(), name="api_login"),
    path("auth/register/", RegisterAPIView.as_view(), name="api_register"),
    path("auth/me/", MeAPIView.as_view(), name="api_me"),
    path("auth/delete/", DeleteAccountAPIView.as_view(), name="api_delete_account"),
    path("uploads/", UploadListAPIView.as_view(), name="api_upload_list"),
    path("uploads/csv/", CSVUploadAPIView.as_view(), name="api_upload_csv"),
    path("dashboard/", DashboardAPIView.as_view(), name="api_dashboard"),
    path("segments/", SegmentAPIView.as_view(), name="api_segments"),
    path("customers/", CustomerListAPIView.as_view(), name="api_customers"),
    path("customers/latest/", CustomerDetailAPIView.as_view(), name="api_customer_latest"),
    path("customers/<int:pk>/", CustomerDetailAPIView.as_view(), name="api_customer_detail"),
    path("opinion/", OpinionAPIView.as_view(), name="api_opinion"),
    path("ai-recommend/", AIRecommendAPIView.as_view(), name="api_ai_recommend"),
    path("ai-recommend/regenerate/", AIRecommendRegenerateAPIView.as_view(), name="api_ai_recommend_regenerate"),
    path(
        "ai-recommend/scenarios/<int:scenario_id>/dashboard/",
        AIRecommendScenarioDashboardAPIView.as_view(),
        name="api_ai_recommend_scenario_dashboard",
    ),
    path("bi/", BIDashboardAPIView.as_view(), name="api_bi_dashboard"),
]
