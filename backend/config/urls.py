from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path, re_path

from config import spa


def health(request):
    """Used by Docker health checks: verifies that the app can reach the database."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("api/health/", health),
    path("api/auth/", include("accounts.urls")),
    path("api/interviews/", include("prep.urls")),
    path("admin/", admin.site.urls),
]

if settings.FRONTEND_DIST:
    urlpatterns.append(re_path(r"^(?!api/|admin/|static/|assets/).*$", spa.index))
