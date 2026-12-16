"""One error shape for the whole API: {"detail": "...", "fields": {"field": ["..."]}}."""
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler


class UpstreamError(APIException):
    """The AI provider failed. The message is safe to show to the user."""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The AI provider returned an error."
    default_code = "upstream_error"


def _flatten(detail):
    if isinstance(detail, dict):
        return {k: _flatten(v) for k, v in detail.items()}
    if isinstance(detail, (list, tuple)):
        flat = []
        for item in detail:
            value = _flatten(item)
            flat.extend(value if isinstance(value, list) else [value])
        return flat
    return str(detail)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, ValidationError):
        data = _flatten(exc.detail)
        if isinstance(data, dict):
            fields = {k: v for k, v in data.items() if k != "non_field_errors"}
            general = data.get("non_field_errors") or []
            message = general[0] if general else "Please check the highlighted fields."
            response.data = {"detail": message, "fields": fields}
        else:
            response.data = {"detail": data[0] if data else "Invalid request.", "fields": {}}
    elif isinstance(response.data, dict) and "detail" in response.data:
        response.data = {"detail": str(response.data["detail"]), "fields": {}}
    return response


def csrf_failure(request, reason=""):
    from django.http import JsonResponse

    return JsonResponse(
        {"detail": "CSRF check failed. Reload the page and try again.", "fields": {}}, status=403
    )
