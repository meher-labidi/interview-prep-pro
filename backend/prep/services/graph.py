"""LangGraph pipeline that prepares an interview:

    research_company -> (research_interviewer) -> generate_questions

Research uses Gemini with Google Search. It is best-effort: a failure there never blocks the interview.
The interviewer step only runs when a name was given.
"""
import logging
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import prompts
from .errors import LLMError
from .llm import complete, parse_json

logger = logging.getLogger(__name__)


class PrepState(TypedDict, total=False):
    job_title: str
    company: str
    location: str
    interviewer: str
    job_description: str
    cv_text: str
    num_questions: int
    company_research: str
    interviewer_research: str
    questions: list[str]


def _clean_research(text: str) -> str:
    return "" if prompts.NO_INFO.lower() in text.lower() else text


def build_graph(llm, search_llm=None, api_key: str = ""):
    def safe_research(prompt: str) -> str:
        try:
            return _clean_research(complete(search_llm, prompt, api_key))
        except LLMError:
            logger.warning("Web research failed; continuing without it")
            return ""

    def research_company(state: PrepState) -> dict:
        if search_llm is None:
            return {"company_research": ""}
        location = state.get("location") or ""
        prompt = prompts.RESEARCH_COMPANY.format(
            company=state["company"],
            job_title=state["job_title"],
            location_hint=f" (location: {location})" if location else "",
            no_info=prompts.NO_INFO,
        )
        return {"company_research": safe_research(prompt)}

    def route_after_company(state: PrepState) -> str:
        return "research_interviewer" if search_llm is not None and state.get("interviewer") else "generate_questions"

    def research_interviewer(state: PrepState) -> dict:
        prompt = prompts.RESEARCH_INTERVIEWER.format(
            interviewer=state["interviewer"], company=state["company"], no_info=prompts.NO_INFO
        )
        return {"interviewer_research": safe_research(prompt)}

    def generate_questions(state: PrepState) -> dict:
        n = state["num_questions"]
        prompt = prompts.QUESTIONS.format(
            n=n,
            untrusted=prompts.UNTRUSTED,
            job_title=state["job_title"],
            company=state["company"],
            location=state.get("location") or "not specified",
            job_description=state["job_description"],
            cv_text=state["cv_text"],
            company_research=state.get("company_research") or "none",
            interviewer_research=state.get("interviewer_research") or "none",
        )
        questions = parse_questions(complete(llm, prompt, api_key), n)
        if not questions:
            raise LLMError("The AI didn't return usable questions. Try again.")
        return {"questions": questions}

    graph = StateGraph(PrepState)
    graph.add_node("research_company", research_company)
    graph.add_node("research_interviewer", research_interviewer)
    graph.add_node("generate_questions", generate_questions)
    graph.add_edge(START, "research_company")
    graph.add_conditional_edges(
        "research_company",
        route_after_company,
        {"research_interviewer": "research_interviewer", "generate_questions": "generate_questions"},
    )
    graph.add_edge("research_interviewer", "generate_questions")
    graph.add_edge("generate_questions", END)
    return graph.compile()


def parse_questions(text: str, n: int) -> list[str]:
    data = parse_json(text)
    items = []
    if isinstance(data, dict):
        items = data.get("questions") or []
    elif isinstance(data, list):
        items = data
    questions = [str(q).strip() for q in items if str(q).strip()]
    if not questions:  # fallback: one question per non-empty line
        for line in text.splitlines():
            line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
            if len(line) > 10 and line.endswith("?"):
                questions.append(line)
    return questions[:n]


def run_prep(llm, *, search_llm=None, api_key: str = "", **state) -> PrepState:
    return build_graph(llm, search_llm, api_key).invoke(state)
