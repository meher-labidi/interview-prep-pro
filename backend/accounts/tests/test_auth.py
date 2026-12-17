from django.contrib.auth.models import User

from config.testing import BaseAPITestCase

GOOD = {"username": "meher", "password": "Str0ng-and-long-pass"}


class RegisterTests(BaseAPITestCase):
    def test_me_is_null_when_anonymous_and_sets_csrf_cookie(self):
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["user"])
        self.assertIn("csrftoken", response.cookies)

    def test_register_logs_in(self):
        response = self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["username"], "meher")
        self.assertEqual(self.client.get("/api/auth/me/").json()["user"]["username"], "meher")

    def test_password_is_stored_hashed(self):
        self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertNotEqual(User.objects.get(username="meher").password, GOOD["password"])

    def test_weak_passwords_rejected(self):
        for password in ("short1", "password1234", "1234567890123"):
            response = self.client.post("/api/auth/register/", {**GOOD, "password": password}, format="json")
            self.assertEqual(response.status_code, 400, password)
            self.assertIn("password", response.json()["fields"])

    def test_username_rules_and_uniqueness_ignore_case(self):
        self.client.post("/api/auth/register/", GOOD, format="json")
        self.client.post("/api/auth/logout/")
        duplicate = self.client.post("/api/auth/register/", {**GOOD, "username": "MEHER"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("username", duplicate.json()["fields"])
        bad = self.client.post("/api/auth/register/", {**GOOD, "username": "bad name!"}, format="json")
        self.assertEqual(bad.status_code, 400)


class LoginTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        User.objects.create_user("meher", password=GOOD["password"])

    def test_login_and_logout(self):
        self.assertEqual(self.client.post("/api/auth/login/", GOOD, format="json").status_code, 200)
        self.assertEqual(self.client.get("/api/interviews/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/interviews/").status_code, 403)

    def test_error_is_identical_for_unknown_user_and_wrong_password(self):
        wrong = self.client.post("/api/auth/login/", {**GOOD, "password": "nope-nope-nope"}, format="json")
        unknown = self.client.post("/api/auth/login/", {"username": "ghost", "password": "nope-nope-nope"}, format="json")
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(wrong.json(), unknown.json())

    def test_login_is_throttled_per_username(self):
        codes = [
            self.client.post("/api/auth/login/", {"username": "meher", "password": f"wrong-password-{i}"}, format="json").status_code
            for i in range(12)
        ]
        self.assertIn(429, codes)
        # even the right password is refused while throttled
        self.assertEqual(self.client.post("/api/auth/login/", GOOD, format="json").status_code, 429)

    def test_login_enforces_csrf(self):
        client = self.csrf_client()
        blocked = client.post("/api/auth/login/", GOOD, format="json")
        self.assertEqual(blocked.status_code, 403)
        self.assertIn("CSRF", blocked.json()["detail"])
        allowed = client.post("/api/auth/login/", GOOD, format="json", HTTP_X_CSRFTOKEN=client.token)
        self.assertEqual(allowed.status_code, 200)

    def test_authenticated_writes_need_csrf_token(self):
        client = self.csrf_client()
        client.post("/api/auth/login/", GOOD, format="json", HTTP_X_CSRFTOKEN=client.token)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.patch("/api/auth/settings/", {"model_name": "gemini-2.5-flash"}, format="json").status_code, 403)
        ok = client.patch("/api/auth/settings/", {"model_name": "gemini-2.5-flash"}, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(ok.status_code, 200)

    def test_session_cookie_flags(self):
        response = self.client.post("/api/auth/login/", GOOD, format="json")
        cookie = response.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")


class RegisterEmailTests(BaseAPITestCase):
    def test_email_is_saved_and_must_be_unique(self):
        payload = {**GOOD, "email": "Meher@Example.com"}
        response = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username="meher").email, "meher@example.com")
        self.client.logout()
        duplicate = self.client.post("/api/auth/register/", {**payload, "username": "other"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("email", duplicate.json().get("fields", duplicate.json()))


class RegisterRobustnessTests(BaseAPITestCase):
    def test_failed_login_step_does_not_leave_an_orphan_account(self):
        from unittest import mock

        self.client.raise_request_exception = False
        with mock.patch("accounts.views.login", side_effect=RuntimeError("session store down")):
            response = self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertEqual(response.status_code, 500)
        self.assertFalse(User.objects.filter(username="meher").exists())
        # The same username can be used right after: it is not "taken".
        retry = self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertEqual(retry.status_code, 201)

    def test_unrelated_database_error_is_not_reported_as_username_taken(self):
        from unittest import mock

        from django.db import IntegrityError

        with mock.patch.object(User.objects, "create_user", side_effect=IntegrityError("something else")):
            response = self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("username", response.json()["fields"])
        self.assertNotIn("already taken", response.json()["detail"])

    def test_username_check_ignores_case_but_a_free_username_works(self):
        self.assertEqual(self.client.post("/api/auth/register/", GOOD, format="json").status_code, 201)
        self.client.logout()
        taken = self.client.post("/api/auth/register/", {**GOOD, "username": "MEHER"}, format="json")
        self.assertEqual(taken.status_code, 400)
        free = self.client.post("/api/auth/register/", {**GOOD, "username": "someone-else"}, format="json")
        self.assertEqual(free.status_code, 201)


class StrayColumnMigrationTests(BaseAPITestCase):
    """A database made by an older version had a NOT NULL email_verified column that broke every sign-up."""

    def test_migration_drops_the_stray_column_and_is_safe_to_repeat(self):
        from importlib import import_module

        from django.db import connection

        migration = import_module("accounts.migrations.0003_drop_stray_email_verified")
        table = "accounts_profile"

        def columns():
            with connection.cursor() as cursor:
                return {c.name for c in connection.introspection.get_table_description(cursor, table)}

        with connection.cursor() as cursor:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN email_verified bool NOT NULL DEFAULT FALSE")
        self.assertIn("email_verified", columns())

        class Editor:  # the migration only needs the connection, quote_name and execute
            def __init__(self):
                self.connection = connection
                self.quote_name = connection.ops.quote_name

            def execute(self, sql):
                with connection.cursor() as cursor:
                    cursor.execute(sql)

        migration.drop_stray_column(None, Editor())
        migration.drop_stray_column(None, Editor())  # a second run does nothing and does not fail
        self.assertNotIn("email_verified", columns())
        self.assertEqual(self.client.post("/api/auth/register/", GOOD, format="json").status_code, 201)
