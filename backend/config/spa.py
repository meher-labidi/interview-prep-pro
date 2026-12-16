"""Serves the React app and its security headers when there is no nginx in front."""
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404

APP_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
ADMIN_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


def index(request):
    """Any non-API path returns index.html; React Router takes over."""
    page = Path(settings.FRONTEND_DIST) / "index.html"
    if not page.is_file():
        raise Http404
    response = FileResponse(page.open("rb"), content_type="text/html")
    response["Cache-Control"] = "no-cache"
    return response


def security_headers(get_response):
    def middleware(request):
        response = get_response(request)
        path = request.path
        if path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
            response["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        elif path.startswith("/admin/"):
            response["Content-Security-Policy"] = ADMIN_CSP
        else:
            response["Content-Security-Policy"] = APP_CSP
        return response

    return middleware
