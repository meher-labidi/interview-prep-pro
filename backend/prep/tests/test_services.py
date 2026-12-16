import json

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from accounts.models import Profile
from prep.services import cv, graph
from prep.services.errors import CVError, LLMError
from prep.services.llm import DemoLLM, complete, content_text, get_llm, get_search_llm, parse_json

LONG_CV = "Python developer with Django, PostgreSQL and Docker experience. " * 3


class FakeLLM:
    """Returns canned answers by TASK marker and records the prompts it received."""

    def __init__(self, answers=None, fail=False):
        self.answers = answers or {}
        self.fail = fail
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        if self.fail:
            raise RuntimeError("search tool not supported")
        task = prompt.splitlines()[0].replace("TASK:", "").strip()
        text = self.answers.get(task, '{"questions": ["Q one?", "Q two?", "Q three?"]}')

        class Msg:
            content = text

        return Msg()


class ParsingTests(SimpleTestCase):
    def test_parse_json_variants(self):
        self.assertEqual(parse_json('{"a": 1}'), {"a": 1})
        self.assertEqual(parse_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(parse_json('Sure! Here it is: {"a": 1} Hope it helps'), {"a": 1})
        self.assertIsNone(parse_json("not json at all"))

    def test_parse_questions(self):
        self.assertEqual(graph.parse_questions('{"questions": ["A?", "B?", "C?"]}', 2), ["A?", "B?"])
        fallback = "1. What is your biggest strength?\n2) Why do you want this job?\nrandom line"
        self.assertEqual(
            graph.parse_questions(fallback, 5),
            ["What is your biggest strength?", "Why do you want this job?"],
        )

    def test_content_text_handles_lists(self):
        self.assertEqual(content_text("hello"), "hello")
        self.assertEqual(content_text([{"type": "text", "text": "he"}, "llo"]), "hello")

    def test_complete_wraps_errors_without_leaking_key(self):
        class Boom:
            def invoke(self, prompt):
                raise RuntimeError("401 invalid api key SECRET123")

        with self.assertRaises(LLMError) as ctx:
            complete(Boom(), "TASK: x", secret="SECRET123")
        self.assertNotIn("SECRET123", str(ctx.exception))
        self.assertIn("API key", str(ctx.exception))


class CVTests(SimpleTestCase):
    def test_txt_upload(self):
        upload = SimpleUploadedFile("cv.txt", LONG_CV.encode())
        self.assertIn("Python developer", cv.extract_text(upload))

    def test_rejects_unknown_extension(self):
        with self.assertRaises(CVError):
            cv.extract_text(SimpleUploadedFile("cv.exe", b"x" * 100))

    def test_rejects_fake_pdf(self):
        with self.assertRaises(CVError):
            cv.extract_text(SimpleUploadedFile("cv.pdf", b"this is not a pdf" * 10))

    def test_too_little_text(self):
        with self.assertRaises(CVError):
            cv.clean_text("hi")

    def test_blank_pdf_gives_friendly_error(self):
        from io import BytesIO

        from pypdf import PdfWriter

        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        buffer = BytesIO()
        writer.write(buffer)
        with self.assertRaises(CVError):
            cv.extract_text(SimpleUploadedFile("cv.pdf", buffer.getvalue()))

    def test_docx(self):
        from io import BytesIO

        from docx import Document

        doc = Document()
        doc.add_paragraph(LONG_CV)
        buffer = BytesIO()
        doc.save(buffer)
        self.assertIn("Django", cv.extract_text(SimpleUploadedFile("cv.docx", buffer.getvalue())))


class GraphTests(SimpleTestCase):
    base = dict(
        job_title="Python Developer",
        company="Acme",
        location="Tunis",
        interviewer="",
        job_description="Build APIs with Django.",
        cv_text=LONG_CV,
        num_questions=2,
    )

    def test_without_search_skips_research(self):
        llm = FakeLLM()
        state = graph.run_prep(llm, search_llm=None, api_key="k", **self.base)
        self.assertEqual(state["questions"], ["Q one?", "Q two?"])
        self.assertEqual(state["company_research"], "")
        self.assertEqual(len(llm.prompts), 1)

    def test_research_company_and_interviewer(self):
        llm = FakeLLM()
        search = FakeLLM({"research_company": "- builds things", "research_interviewer": "- CTO"})
        state = graph.run_prep(llm, search_llm=search, api_key="k", **{**self.base, "interviewer": "Jane Doe"})
        self.assertEqual(state["company_research"], "- builds things")
        self.assertEqual(state["interviewer_research"], "- CTO")
        self.assertIn("- builds things", llm.prompts[-1])

    def test_interviewer_step_skipped_without_name(self):
        search = FakeLLM({"research_company": "- builds things"})
        graph.run_prep(FakeLLM(), search_llm=search, api_key="k", **self.base)
        self.assertEqual(len(search.prompts), 1)

    def test_research_failure_never_blocks_the_interview(self):
        state = graph.run_prep(FakeLLM(), search_llm=FakeLLM(fail=True), api_key="k", **{**self.base, "interviewer": "Jane"})
        self.assertEqual(state["company_research"], "")
        self.assertEqual(len(state["questions"]), 2)

    def test_no_info_answer_is_dropped(self):
        search = FakeLLM({"research_company": "No reliable information found."})
        state = graph.run_prep(FakeLLM(), search_llm=search, api_key="k", **self.base)
        self.assertEqual(state["company_research"], "")

    def test_unusable_questions_raise(self):
        with self.assertRaises(LLMError):
            graph.run_prep(FakeLLM({"questions": "nothing useful"}), search_llm=None, api_key="k", **self.base)


class ProviderTests(TestCase):
    def test_demo_model_without_key(self):
        from django.contrib.auth.models import User

        profile = User.objects.create_user("p", password="x").profile
        llm, is_demo = get_llm(profile)
        self.assertTrue(is_demo)
        self.assertIsInstance(llm, DemoLLM)
        self.assertIsNone(get_search_llm(llm, profile))

    def test_builds_real_clients_and_search_tool(self):
        from django.contrib.auth.models import User

        profile = User.objects.create_user("q", password="x").profile
        profile.set_api_key("AIzaSyFAKE-KEY-FOR-TESTS-0123456789")
        llm, is_demo = get_llm(profile)
        self.assertFalse(is_demo)
        self.assertEqual(type(llm).__name__, "ChatGoogleGenerativeAI")
        self.assertIsNotNone(get_search_llm(llm, profile))

    def test_demo_model_can_write_up_to_fifty_distinct_questions(self):
        for count in (5, 25, 50):
            reply = DemoLLM().invoke(f"TASK: questions\nWrite exactly {count} interview questions")
            questions = json.loads(reply.content)["questions"]
            self.assertEqual(len(questions), count)
            self.assertEqual(len(set(questions)), count)
