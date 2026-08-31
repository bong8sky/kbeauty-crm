"""
URL configuration for CRM project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve as static_serve
from CRM.spa_views import spa_index

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('customers.api.urls')),
    path('accounts/', include('accounts.urls')),
    path('customers/', include('customers.urls')),
    path('api/social/', include('social.urls')),
]

# Vue SPA (빌드 후)
if (settings.FRONTEND_DIST / 'index.html').exists():
    urlpatterns += [
        re_path(r'^assets/(?P<path>.*)$', static_serve, {
            'document_root': settings.FRONTEND_DIST / 'assets',
        }),
        re_path(r'^.*$', spa_index, name='spa'),
    ]
else:
    from django.shortcuts import render

    def index(request):
        return render(request, 'index.html')

    urlpatterns.insert(1, path('', index, name='index'))

# 주의: media/ (업로드된 CSV 원본 등 사용자 PII 포함)는 공개 정적 파일로 서빙하지 않는다.
# 프런트엔드는 UploadedCSVSerializer를 통해서만 데이터를 받고, 원본 파일 URL은 노출하지 않는다.
# 인증 없이 누구나 /media/csv_uploads/<filename>으로 직접 접근 가능했던 경로를 제거.
