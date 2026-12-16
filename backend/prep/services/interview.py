"""Interview turn logic: feedback on one answer, and the final summary."""
import logging

from django.conf import settings

from . import prompts
from .errors import LLMError
from .llm import complete, parse_json

logger = logging.getLogger(__name__)


def evaluate_answer(llm, session, question_text: str, answer: str, api_key: str = "") -> tuple[int | None, str]:
    prompt = prompts.FEEDBACK.format(
        untrusted=prompts.UNTRUSTED,
        job_title=session.job_title,
        company=session.company,
        job_description=session.job_description[: settings.MAX_JOB_CHARS],
        cv_text=session.cv_text[: settings.MAX_CV_CHARS],
        question=question_text,
        answer=answer,
    )
    raw = complete(llm, prompt, api_key)
    data = parse_json(raw)
    if isinstance(data, dict) and data.get("feedback"):
        score = data.get("score")
        try:
            score = max(1, min(10, int(round(float(score)))))
        except (TypeError, ValueError):
            score = None
        return score, str(data["feedback"]).strip()
    logger.info("Feedback was not valid JSON; using the raw text.")
    return None, raw


def build_summary(llm, session, api_key: str = "") -> str:
    blocks = []
    for q in session.questions.exclude(answer="").order_by("position"):
        score = f"{q.score}/10" if q.score is not None else "n/a"
        blocks.append(f"Q{q.position}: {q.text}\nAnswer: {q.answer}\nScore: {score}\nFeedback: {q.feedback}")
    if not blocks:
        raise LLMError("Answer at least one question before finishing.")
    prompt = prompts.SUMMARY.format(
        untrusted=prompts.UNTRUSTED,
        job_title=session.job_title,
        company=session.company,
        transcript="\n\n".join(blocks),
    )
    return complete(llm, prompt, api_key)
