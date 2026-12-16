from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, override_settings

from accounts import crypto
from accounts.models import Profile
from config.testing import BaseAPITestCase
from prep.services.errors import LLMError

KEY = "AIzaSyFAKE-KEY-FOR-TESTS-0123456789"
PASSWORD = "Str0ng-and-long-pass"


class SettingsApiTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user("u", password=PASSWORD)
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/auth/settings/").status_code, 403)

    def test_key_is_encrypted_at_rest_and_never_returned(self):
        response = self.client.patch("/api/auth/settings/", {"api_key": KEY, "provider": "gemini"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["user"]["settings"]["has_api_key"])
        self.assertNotIn(KEY, response.content.decode())
        self.assertNotIn(KEY, self.client.get("/api/auth/settings/").content.decode())
        self.assertNotIn(KEY, self.client.get("/api/auth/me/").content.decode())
        profile = Profile.objects.get(user=self.user)
        self.assertNotIn(KEY, profile.api_key_enc)
        self.assertEqual(profile.get_api_key(), KEY)

    def test_partial_update_keeps_existing_key(self):
        self.client.patch("/api/auth/settings/", {"api_key": KEY}, format="json")
        self.client.patch("/api/auth/settings/", {"provider": "gemini", "model_name": "gemini-2.5-flash"}, format="json")
        profile = Profile.objects.get(user=self.user)
        self.assertEqual(profile.get_api_key(), KEY)
        self.assertEqual((profile.provider, profile.model_name), ("gemini", "gemini-2.5-flash"))

    def test_remove_key(self):
        self.client.patch("/api/auth/settings/", {"api_key": KEY}, format="json")
        self.client.patch("/api/auth/settings/", {"remove_api_key": True}, format="json")
        self.assertFalse(Profile.objects.get(user=self.user).has_api_key)

    def test_validation(self):
        self.assertEqual(self.client.patch("/api/auth/settings/", {"api_key": "short"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch("/api/auth/settings/", {"model_name": "bad name!"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch("/api/auth/settings/", {"provider": "evil"}, format="json").status_code, 400)
        # OpenAI is no longer offered.
        self.assertEqual(self.client.patch("/api/auth/settings/", {"provider": "openai"}, format="json").status_code, 400)

    def test_key_test_endpoint(self):
        self.assertEqual(self.client.post("/api/auth/settings/test-key/").status_code, 400)
        self.client.patch("/api/auth/settings/", {"api_key": KEY}, format="json")
        with mock.patch("accounts.views.get_llm", return_value=(object(), False)), mock.patch(
            "accounts.views.complete", return_value="OK"
        ):
            ok = self.client.post("/api/auth/settings/test-key/")
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["ok"])
        with mock.patch("accounts.views.get_llm", return_value=(object(), False)), mock.patch(
            "accounts.views.complete", side_effect=LLMError("The AI provider rejected your API key.")
        ):
            bad = self.client.post("/api/auth/settings/test-key/")
        self.assertEqual(bad.status_code, 502)
        self.assertIn("rejected your API key", bad.json()["detail"])

    def test_delete_account_needs_the_right_password(self):
        self.client.patch("/api/auth/settings/", {"api_key": KEY}, format="json")
        wrong = self.client.post("/api/auth/delete-account/", {"password": "wrong-password"}, format="json")
        self.assertEqual(wrong.status_code, 400)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        ok = self.client.post("/api/auth/delete-account/", {"password": PASSWORD}, format="json")
        self.assertEqual(ok.status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(Profile.objects.exists())


class CryptoTests(SimpleTestCase):
    def test_round_trip(self):
        self.assertEqual(crypto.decrypt(crypto.encrypt("secret")), "secret")

    def test_unreadable_token_returns_empty(self):
        token = crypto.encrypt("secret")
        with override_settings(SECRET_KEY="another-secret-key", ENCRYPTION_KEY=""):
            self.assertEqual(crypto.decrypt(token), "")
        self.assertEqual(crypto.decrypt(""), "")

    def test_key_rotation_keeps_old_data_readable(self):
        from cryptography.fernet import Fernet

        old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
        with override_settings(ENCRYPTION_KEY=old):
            token = crypto.encrypt("secret")
        with override_settings(ENCRYPTION_KEY=f"{new},{old}"):
            self.assertEqual(crypto.decrypt(token), "secret")
            self.assertNotEqual(crypto.encrypt("x"), token)
        with override_settings(ENCRYPTION_KEY=new):
            self.assertEqual(crypto.decrypt(token), "")
