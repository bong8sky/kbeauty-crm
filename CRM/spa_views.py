from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.cache import never_cache


@never_cache
def spa_index(request):
    index_path = Path(settings.FRONTEND_DIST) / "index.html"
    if not index_path.exists():
        raise Http404("frontend/dist가 없습니다. frontend 폴더에서 npm run build를 실행하세요.")
    return FileResponse(index_path.open("rb"), content_type="text/html")
