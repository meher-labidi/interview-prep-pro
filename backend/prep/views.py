import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from accounts.models import get_profile
from config.exceptions import UpstreamError

from .models import InterviewSession, Question
from .serializers import AnswerSerializer, CreateInterviewSerializer, session_detail, session_summary
from .services.errors import LLMError
from .services.graph import run_prep
from .services.interview import build_summary, evaluate_answer
from .services.llm import get_llm, get_search_llm

logger = logging.getLogger(__name__)


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This was already done in another tab. Reload the page."
    default_code = "conflict"


def own_session(request, pk) -> InterviewSession:
    # Filtering by user means other people's interviews simply do not exist (404, not 403).
    return get_object_or_404(InterviewSession, pk=pk, user=request.user)


class InterviewListCreateView(APIView):
    throttle_classes = [UserRateThrottle, ScopedRateThrottle]

    @property
    def throttle_scope(self):
        # Listing is cheap: only creating an interview spends the user's AI quota.
        return "llm" if self.request.method == "POST" else None

    def get(self, request):
        sessions = (
            request.user.interview_sessions.annotate(
                ann_total=Count("questions"),
                ann_answered=Count("questions", filter=~Q(questions__answer="")),
                ann_avg=Avg("questions__score"),
            )
        )[:100]
        return Response({"results": [session_summary(s) for s in sessions]})

    def post(self, request):
        serializer = CreateInterviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        since = timezone.now() - timedelta(days=1)
        if request.user.interview_sessions.filter(created_at__gte=since).count() >= settings.MAX_SESSIONS_PER_DAY:
            raise ValidationError(
                {"non_field_errors": [f"Daily limit reached ({settings.MAX_SESSIONS_PER_DAY} interviews per day). Try again tomorrow."]}
            )

        profile = get_profile(request.user)
        try:
            llm, is_demo = get_llm(profile)
            search_llm = get_search_llm(llm, profile) if data["use_research"] else None
            state = run_prep(
                llm,
                search_llm=search_llm,
                api_key=profile.get_api_key(),
                job_title=data["job_title"],
                company=data["company"],
                location=data["location"],
                interviewer=data["interviewer"],
                job_description=data["job_description"],
                cv_text=data["cv_final"],
                num_questions=data["num_questions"],
            )
        except LLMError as exc:
            raise UpstreamError(str(exc))

        with transaction.atomic():
            session = InterviewSession.objects.create(
                user=request.user,
                job_title=data["job_title"],
                company=data["company"],
                location=data["location"],
                interviewer=data["interviewer"],
                job_description=data["job_description"],
                cv_text=data["cv_final"],
                company_research=state.get("company_research", ""),
                interviewer_research=state.get("interviewer_research", ""),
                used_demo=is_demo,
            )
            Question.objects.bulk_create(
                [Question(session=session, position=i, text=q) for i, q in enumerate(state["questions"], start=1)]
            )
        return Response(session_detail(session), status=status.HTTP_201_CREATED)


class InterviewDetailView(APIView):
    def get(self, request, pk):
        return Response(session_detail(own_session(request, pk)))

    def delete(self, request, pk):
        own_session(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AnswerView(APIView):
    throttle_classes = [UserRateThrottle, ScopedRateThrottle]
    throttle_scope = "llm"

    def post(self, request, pk):
        session = own_session(request, pk)
        if session.is_finished:
            raise ValidationError({"non_field_errors": ["This interview is finished."]})
        serializer = AnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answer = serializer.validated_data["answer"]

        question = session.next_question()
        if question is None:
            raise ValidationError({"non_field_errors": ["There are no more questions. Finish the interview to get your report."]})

        profile = get_profile(request.user)
        try:
            llm, _ = get_llm(profile)
            score, feedback = evaluate_answer(llm, session, question.text, answer, profile.get_api_key())
        except LLMError as exc:
            raise UpstreamError(str(exc))

        # Re-check under a row lock: a double click or a second tab must not answer the same question twice.
        with transaction.atomic():
            locked = Question.objects.select_for_update().get(pk=question.pk)
            if locked.answer:
                raise Conflict()
            locked.answer, locked.feedback, locked.score = answer, feedback, score
            locked.answered_at = timezone.now()
            locked.save(update_fields=["answer", "feedback", "score", "answered_at"])
        return Response(session_detail(session))


class FinishView(APIView):
    throttle_classes = [UserRateThrottle, ScopedRateThrottle]
    throttle_scope = "llm"

    def post(self, request, pk):
        session = own_session(request, pk)
        if session.is_finished:
            return Response(session_detail(session))
        profile = get_profile(request.user)
        try:
            llm, _ = get_llm(profile)
            summary = build_summary(llm, session, profile.get_api_key())
        except LLMError as exc:
            raise UpstreamError(str(exc))
        session.summary = summary
        session.status = InterviewSession.FINISHED
        session.save(update_fields=["summary", "status"])
        return Response(session_detail(session))
