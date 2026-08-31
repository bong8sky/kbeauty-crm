from django.urls import path
from social.views import (
    TrustSummaryView,
    SentimentSummaryView,
    KeywordRankingView,
    KeywordConfigView,
    KeywordConfigDetailView,
    CollectView,
    AnalyzeView,
    ProductSentimentMapView,
    InsightView,
    IntegratedSolutionView,
    ResetDataView,
)

urlpatterns = [
    path('trust-summary/',         TrustSummaryView.as_view()),
    path('sentiment-summary/',     SentimentSummaryView.as_view()),
    path('keywords/',              KeywordRankingView.as_view()),
    path('keywords/config/',       KeywordConfigView.as_view()),
    path('keywords/config/<int:pk>/', KeywordConfigDetailView.as_view()),
    path('collect/',               CollectView.as_view()),

    path('analyze/',         AnalyzeView.as_view()),
    path('keywords/product-sentiment-map/', ProductSentimentMapView.as_view()),
    path('insight/',               InsightView.as_view()),
    path('integrated-solution/',   IntegratedSolutionView.as_view()),
    path('reset/',                 ResetDataView.as_view()),
]