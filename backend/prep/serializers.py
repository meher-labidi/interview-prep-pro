from django.conf import settings
from rest_framework import serializers

from .models import InterviewSession
from .services import cv
from .services.errors import CVError


# Allowed interview lengths: short drills up to 25, plus longer sessions up to 50.
QUESTION_COUNTS = [5, 10, 15, 20, 25, 30, 40, 50]


def _track(session: InterviewSession, questions) -> list[dict]:
    return [{"position": q.position, "answered": q.is_answered, "score": q.score} for q in questions]


def session_summary(session: InterviewSession) -> dict:
    # The list view annotates these values to avoid one query per row.
    if hasattr(session, "ann_total"):
        total, answered = session.ann_total, session.ann_answered
        avg = round(session.ann_avg, 1) if session.ann_avg is not None else None
    else:
        total, answered, avg = session.total_questions, session.answered_count, session.average_score
    return {
        "id": session.pk,
        "job_title": session.job_title,
        "company": session.company,
        "status": session.status,
        "used_demo": session.used_demo,
        "created_at": session.created_at,
        "answered_count": answered,
        "total_questions": total,
        "average_score": avg,
    }


def session_detail(session: InterviewSession) -> dict:
    """Future questions are never sent to the browser, only answered ones and the current one."""
    questions = list(session.questions.all())
    answered = [q for q in questions if q.is_answered]
    current = next((q for q in questions if not q.is_answered), None)
    data = session_summary(session)
    data.update(
        {
            "location": session.location,
            "interviewer": session.interviewer,
            "summary": session.summary,
            "company_research": session.company_research,
            "interviewer_research": session.interviewer_research,
            "turns": [
                {"position": q.position, "question": q.text, "answer": q.answer, "feedback": q.feedback, "score": q.score}
                for q in answered
            ],
            "current": {"position": current.position, "question": current.text} if current else None,
            "track": _track(session, questions),
        }
    )
    return data


class CreateInterviewSerializer(serializers.Serializer):
    job_title = serializers.CharField(max_length=150)
    company = serializers.CharField(max_length=150)
    location = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    interviewer = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    job_description = serializers.CharField(max_length=20000)
    cv_file = serializers.FileField(required=False, allow_empty_file=False)
    cv_text = serializers.CharField(required=False, allow_blank=True, max_length=60000, default="")
    num_questions = serializers.ChoiceField(choices=QUESTION_COUNTS, default=10)
    use_research = serializers.BooleanField(required=False, default=True)

    def validate_num_questions(self, value):
        return int(value)

    def validate_job_title(self, value):
        return value.strip()

    def validate_company(self, value):
        return value.strip()

    def validate_job_description(self, value):
        value = value.strip()
        if len(value) < 30:
            raise serializers.ValidationError("Paste the full job description (at least a few sentences).")
        return value[: settings.MAX_JOB_CHARS]

    def validate(self, attrs):
        uploaded, pasted = attrs.get("cv_file"), (attrs.get("cv_text") or "").strip()
        if not uploaded and not pasted:
            raise serializers.ValidationError({"cv_file": ["Upload your CV or paste its text."]})
        try:
            attrs["cv_final"] = cv.extract_text(uploaded) if uploaded else cv.clean_text(pasted)
        except CVError as exc:
            raise serializers.ValidationError({"cv_file" if uploaded else "cv_text": [str(exc)]})
        return attrs


class AnswerSerializer(serializers.Serializer):
    answer = serializers.CharField(max_length=settings.MAX_ANSWER_CHARS, trim_whitespace=True)

    def validate_answer(self, value):
        if len(value.strip()) < 5:
            raise serializers.ValidationError("Write a longer answer first.")
        return value.strip()
