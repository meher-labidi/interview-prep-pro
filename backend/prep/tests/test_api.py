from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from config.testing import BaseAPITestCase
from prep.models import InterviewSession, Question
from prep.services.errors import LLMError

CV = "Python developer with Django, PostgreSQL and Docker experience. " * 3
JOB = "We are hiring a Python backend developer to build APIs with Django and PostgreSQL."
ANSWER = "I would add caching and a queue, and measure latency before and after. " * 3


def payload(**extra):
    data = {
        "job_title": "Python Developer",
        "company": "Acme",
        "location": "Tunis",
        "interviewer": "",
        "job_description": JOB,
        "cv_text": CV,
        "num_questions": 5,
        "use_research": False,
    }
    data.update(extra)
    return data


class InterviewApiTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user("u", password="Str0ng-and-long-pass")
        self.client.force_login(self.user)

    def create(self, **extra):
        response = self.client.post("/api/interviews/", payload(**extra), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def answer(self, pk, text=ANSWER):
        return self.client.post(f"/api/interviews/{pk}/answer/", {"answer": text}, format="json")

    def test_longer_sessions_up_to_fifty_questions(self):
        for count in (25, 50):
            self.assertEqual(self.create(num_questions=count)["total_questions"], count)

    def test_unsupported_question_counts_are_rejected(self):
        for count in (3, 7, 51, 100):
            response = self.client.post("/api/interviews/", payload(num_questions=count), format="json")
            self.assertEqual(response.status_code, 400, count)

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/interviews/").status_code, 403)
        self.assertEqual(self.client.post("/api/interviews/", payload(), format="json").status_code, 403)

    def test_full_flow_in_demo_mode(self):
        session = self.create()
        self.assertTrue(session["used_demo"])
        self.assertEqual(session["total_questions"], 5)
        self.assertEqual(session["turns"], [])
        self.assertEqual(session["current"]["position"], 1)

        pk = session["id"]
        for expected in range(1, 5):
            data = self.answer(pk).json()
            self.assertEqual(data["answered_count"], expected)
            self.assertEqual(data["current"]["position"], expected + 1)
        last = self.answer(pk).json()
        self.assertIsNone(last["current"])
        self.assertEqual(len(last["turns"]), 5)

        finished = self.client.post(f"/api/interviews/{pk}/finish/").json()
        self.assertEqual(finished["status"], "finished")
        self.assertIn("Demo mode", finished["summary"])
        self.assertEqual(self.answer(pk).status_code, 400)  # finished interviews are read-only

    def test_future_questions_are_never_sent(self):
        session = self.create()
        future = Question.objects.get(session_id=session["id"], position=3).text
        self.assertNotIn(future, str(session))
        self.assertNotIn(future, self.client.get(f"/api/interviews/{session['id']}/").content.decode())

    def test_list_values_match_detail(self):
        pk = self.create()["id"]
        self.answer(pk)
        row = self.client.get("/api/interviews/").json()["results"][0]
        self.assertEqual((row["answered_count"], row["total_questions"]), (1, 5))
        self.assertIsNotNone(row["average_score"])

    def test_answer_validation(self):
        pk = self.create()["id"]
        self.assertEqual(self.answer(pk, "no").status_code, 400)
        self.assertEqual(self.answer(pk, "x" * 4001).status_code, 400)
        self.assertEqual(self.client.post(f"/api/interviews/{pk}/answer/", {}, format="json").status_code, 400)

    def test_finish_needs_an_answer(self):
        pk = self.create()["id"]
        response = self.client.post(f"/api/interviews/{pk}/finish/")
        self.assertEqual(response.status_code, 502)
        self.assertIn("at least one question", response.json()["detail"])

    def test_other_users_get_404_everywhere(self):
        pk = self.create()["id"]
        self.client.force_login(User.objects.create_user("other", password="Str0ng-and-long-pass"))
        self.assertEqual(self.client.get(f"/api/interviews/{pk}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/interviews/{pk}/").status_code, 404)
        self.assertEqual(self.answer(pk).status_code, 404)
        self.assertEqual(self.client.post(f"/api/interviews/{pk}/finish/").status_code, 404)
        self.assertEqual(self.client.get("/api/interviews/").json()["results"], [])

    def test_delete(self):
        pk = self.create()["id"]
        self.assertEqual(self.client.delete(f"/api/interviews/{pk}/").status_code, 204)
        self.assertFalse(InterviewSession.objects.exists())
        self.assertFalse(Question.objects.exists())

    def test_create_validation_errors(self):
        short = self.client.post("/api/interviews/", payload(job_description="short"), format="json")
        self.assertEqual(short.status_code, 400)
        self.assertIn("job_description", short.json()["fields"])
        no_cv = self.client.post("/api/interviews/", payload(cv_text=""), format="json")
        self.assertEqual(no_cv.status_code, 400)
        self.assertIn("cv_file", no_cv.json()["fields"])
        self.assertFalse(InterviewSession.objects.exists())

    def test_cv_file_upload_multipart(self):
        data = payload(use_research="false")
        del data["cv_text"]
        data["cv_file"] = SimpleUploadedFile("cv.txt", CV.encode(), content_type="text/plain")
        response = self.client.post("/api/interviews/", data, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn("Python developer", InterviewSession.objects.get().cv_text)

    def test_bad_cv_file_rejected(self):
        data = payload()
        del data["cv_text"]
        data["cv_file"] = SimpleUploadedFile("cv.exe", b"MZ" + b"x" * 200)
        response = self.client.post("/api/interviews/", data, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertIn("cv_file", response.json()["fields"])

    @override_settings(MAX_SESSIONS_PER_DAY=1)
    def test_daily_limit(self):
        self.create()
        response = self.client.post("/api/interviews/", payload(), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Daily limit", response.json()["detail"])

    @override_settings(DEMO_MODE=False)
    def test_without_key_and_without_demo_mode(self):
        response = self.client.post("/api/interviews/", payload(), format="json")
        self.assertEqual(response.status_code, 502)
        self.assertIn("API key", response.json()["detail"])
        self.assertFalse(InterviewSession.objects.exists())

    def test_ai_failure_saves_nothing_and_gives_a_clear_message(self):
        with mock.patch("prep.views.run_prep", side_effect=LLMError("The AI provider rejected your API key.")):
            response = self.client.post("/api/interviews/", payload(), format="json")
        self.assertEqual(response.status_code, 502)
        self.assertIn("rejected your API key", response.json()["detail"])
        self.assertFalse(InterviewSession.objects.exists())

    def test_failed_answer_is_not_saved_so_it_can_be_retried(self):
        pk = self.create()["id"]
        with mock.patch("prep.views.evaluate_answer", side_effect=LLMError("Rate limit reached.")):
            self.assertEqual(self.answer(pk).status_code, 502)
        self.assertEqual(InterviewSession.objects.get(pk=pk).answered_count, 0)

    def test_double_submit_returns_conflict(self):
        pk = self.create()["id"]

        def evaluate_and_race(llm, session, question_text, answer, api_key=""):
            # another tab answers the same question while the AI is thinking
            Question.objects.filter(session_id=pk, position=1).update(answer="from another tab")
            return 7, "fine"

        with mock.patch("prep.views.evaluate_answer", side_effect=evaluate_and_race):
            response = self.answer(pk)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Question.objects.get(session_id=pk, position=1).answer, "from another tab")

    def test_research_is_saved_when_available(self):
        class Search:
            def invoke(self, prompt):
                class Msg:
                    content = "- Acme builds things"

                return Msg()

        with mock.patch("prep.views.get_search_llm", return_value=Search()):
            data = self.create(use_research=True)
        self.assertEqual(data["company_research"], "- Acme builds things")

    def test_user_text_is_returned_as_data_not_html(self):
        data = self.create(job_title="<script>alert(1)</script>")
        self.assertEqual(data["job_title"], "<script>alert(1)</script>")  # React escapes it when rendering
        self.assertEqual(self.client.get(f"/api/interviews/{data['id']}/")["Content-Type"], "application/json")

    def test_llm_endpoints_are_rate_limited(self):
        codes = [self.client.post("/api/interviews/", payload(job_description="x"), format="json").status_code for _ in range(130)]
        self.assertIn(429, codes)


class HealthTests(BaseAPITestCase):
    def test_health(self):
        self.assertEqual(self.client.get("/api/health/").json(), {"status": "ok"})
