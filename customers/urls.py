from django.urls import path
from django.views.generic import RedirectView

app_name = 'customers'

urlpatterns = [
    path('upload/', RedirectView.as_view(url='/upload', permanent=False), name='upload_csv'),
    path('dashboard/', RedirectView.as_view(url='/dashboard', permanent=False), name='dashboard'),
    path('segment/', RedirectView.as_view(url='/segment', permanent=False), name='segment'),
    path('single-customer/', RedirectView.as_view(url='/customer', permanent=False), name='single_customer'),
    path('opinion/', RedirectView.as_view(url='/opinion', permanent=False), name='opinion'),
    path('ai-recommend/', RedirectView.as_view(url='/ai-recommend', permanent=False), name='ai_recommend'),
]
