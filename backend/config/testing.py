from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase


class BaseAPITestCase(APITestCase):
    """Clears the throttle cache between tests so rate limits don't leak from one test to another."""

    def setUp(self):
        super().setUp()
        cache.clear()

    def csrf_client(self):
        """A client that enforces CSRF like a browser, and has fetched its token."""
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/auth/me/")
        client.token = client.cookies["csrftoken"].value
        return client
