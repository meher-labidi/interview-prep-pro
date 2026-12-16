"""Thin wrapper around the Gemini client + a simulated 'demo' model."""
import json
import logging
import re
from dataclasses import dataclass

from django.conf import settings

from accounts.models import Profile

from .errors import LLMError

logger = logging.getLogger(__name__)


@dataclass
class _Msg:
    content: str


DEMO_QUESTIONS = [
    "Tell me about yourself and why this role interests you.",
    "What attracted you to our company?",
    "Walk me through a project from your CV that you are most proud of. What was your part?",
    "What are your strongest technical skills, and how have you used them recently?",
    "Describe your typical workday and how you organise your tasks.",
    "How do you keep your skills up to date?",
    "Tell me about a time you learned a new technology quickly. How did you approach it?",
    "How do you make sure your code is reliable before it reaches production?",
    "What do you do when you are asked to use a technology you don't know yet?",
    "Describe a hard technical problem you solved. How did you debug it?",
    "How do you structure a backend service so it stays easy to test and maintain?",
    "Tell me about a time you disagreed with a teammate. What happened?",
    "How do you handle feedback on your work, especially critical feedback?",
    "Describe a mistake you made at work and what you changed afterwards.",
    "How do you prioritise when everything seems urgent?",
    "Explain a complex technical idea to someone without a technical background.",
    "How do you approach code reviews, both giving and receiving them?",
    "What is your process for estimating how long a task will take?",
    "Tell me about a time you had to meet a tight deadline. What did you cut, and why?",
    "How do you document your work so others can pick it up?",
    "How would you design an API that must handle sudden spikes of traffic?",
    "How do you design a database schema for a new feature? What do you consider first?",
    "What strategies do you use to find and fix performance bottlenecks?",
    "Describe how you would set up automated testing for a new project.",
    "How do you handle errors and logging in a production system?",
    "Tell me about a time you improved an existing process or system.",
    "How do you balance writing quick solutions against long-term code quality?",
    "Describe how you would secure a web application that stores user data.",
    "How do you manage technical debt on a project with a deadline?",
    "Tell me about a time you worked with a difficult stakeholder or client.",
    "How would you migrate a live system to a new database without downtime?",
    "Describe your experience with version control and your branching strategy.",
    "How do you decide when to build something yourself and when to use a library?",
    "Tell me about a time you had to work with unclear requirements.",
    "How would you investigate a bug that only happens in production?",
    "What does a good deployment pipeline look like to you?",
    "How do you mentor or support less experienced teammates?",
    "Describe a time you had to push back on a decision. How did you do it?",
    "How would you monitor a service and decide when to alert the team?",
    "Explain how you would scale a service from one hundred to one million users.",
    "Tell me about a project that failed or was cancelled. What did you learn?",
    "How do you make trade-offs between consistency, availability and speed?",
    "Describe how you would handle a security incident discovered on a Friday evening.",
    "How do you keep a team aligned when priorities change suddenly?",
    "What would you do in your first ninety days in this role?",
    "How do you measure whether the work you delivered was a success?",
    "Where do you want to be in two years, and how does this role help?",
    "What is the most important lesson you have learned in your career so far?",
    "Why should we hire you over other candidates?",
    "Do you have questions for us?",
]


class DemoLLM:
    """Canned answers so the whole app can be tried without any API key."""

    is_demo = True

    def invoke(self, prompt: str):
        task = prompt.strip().splitlines()[0].replace("TASK:", "").strip()
        if task == "questions":
            count = _first_int(re.search(r"Write exactly (\d+)", prompt)) or 8
            return _Msg(json.dumps({"questions": DEMO_QUESTIONS[:count]}))
        if task == "feedback":
            answer = prompt.split("<answer>")[-1].split("</answer>")[0].strip()
            words = len(answer.split())
            score = 4 if words < 15 else 6 if words < 50 else 7
            return _Msg(
                json.dumps(
                    {
                        "score": score,
                        "feedback": (
                            "[Demo mode: simulated feedback] "
                            f"Your answer has about {words} words. A strong answer states the situation, "
                            "your own action, and a measurable result. Add a concrete example and finish "
                            "with what you learned. Add your own API key in Settings for real feedback."
                        ),
                    }
                )
            )
        if task == "summary":
            return _Msg(
                "[Demo mode: simulated summary]\n"
                "Overall: you answered the questions; real feedback needs your own API key.\n"
                "Strengths:\n- You completed the session.\n"
                "To improve:\n- Use concrete examples with numbers.\n"
                "Next steps:\n- Add your API key in Settings and run a real session."
            )
        return _Msg("No reliable information found.")


def _first_int(match):
    return int(match.group(1)) if match else None


def get_llm(profile: Profile):
    """Return (llm, is_demo). Raises LLMError with a user-friendly message."""
    key = profile.get_api_key()
    if not key:
        if settings.DEMO_MODE:
            return DemoLLM(), True
        raise LLMError("Add your API key in Settings before starting an interview.")
    model = profile.effective_model
    timeout = settings.LLM_TIMEOUT_SECONDS
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(model=model, google_api_key=key, temperature=0.7, timeout=timeout, max_retries=1)
    except Exception as exc:  # misconfiguration, not the user's fault in most cases
        logger.exception("Could not create the LLM client")
        raise LLMError("The AI client could not be created. Check the provider and model name in Settings.") from exc
    return llm, False


def get_search_llm(llm, profile: Profile):
    """Return a version of the model that can use Google Search (Gemini only), or None.

    Web research is optional: the demo model has no search tool, so research is skipped.
    """
    if profile.provider != Profile.GEMINI or getattr(llm, "is_demo", False):
        return None
    try:
        return llm.bind_tools([{"google_search": {}}])
    except Exception:
        logger.warning("Could not enable Google Search for this model", exc_info=True)
        return None


def content_text(content) -> str:
    """Models return a string or a list of content parts depending on provider/version."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    return str(content)


def _friendly(exc: Exception) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(s in text for s in ("api key not valid", "invalid api key", "incorrect api key", "401", "unauthenticated", "api_key_invalid")):
        return "The AI provider rejected your API key. Check it in Settings."
    if any(s in text for s in ("429", "quota", "rate limit", "resourceexhausted", "resource_exhausted")):
        return "Your AI provider's rate limit or quota was reached. Wait a minute and try again."
    if any(s in text for s in ("404", "not found", "model_not_found", "is not supported")):
        return "The AI provider doesn't know this model name. Check the model in Settings."
    if any(s in text for s in ("403", "permission", "forbidden")):
        return "Your API key doesn't have permission to use this model. Check your provider account."
    if "timeout" in text or "timed out" in text:
        return "The AI provider took too long to answer. Try again."
    return "The AI provider returned an error. Try again, or check your key and model in Settings."


def complete(llm, prompt: str, secret: str = "") -> str:
    try:
        message = llm.invoke(prompt)
    except Exception as exc:
        detail = str(exc)[:300]
        if secret:
            detail = detail.replace(secret, "***")
        logger.warning("LLM call failed: %s: %s", type(exc).__name__, detail)
        raise LLMError(_friendly(exc)) from exc
    text = content_text(message.content).strip()
    if not text:
        raise LLMError("The AI returned an empty answer. Try again.")
    return text


def parse_json(text: str):
    """Parse JSON from an LLM answer, tolerating code fences and extra prose. Returns None on failure."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        return json.loads(text)
    except ValueError:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start, end = text.find(open_c), text.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except ValueError:
                continue
    return None
