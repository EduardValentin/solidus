import re
from itertools import pairwise

BUSINESS_QUESTIONS = (
    "Are revenue, profit and free cash flow growing over the ten years?",
    "Is profitability holding?",
    "Does profit turn into cash?",
    "Can the balance sheet carry the debt?",
    "Is the moat widening, stable or narrowing?",
)
MANAGEMENT_QUESTIONS = (
    "Did it deliver what it guided and targeted?",
    "Did the cash it spent on buybacks and acquisitions earn a return?",
    "Do ownership and pay align it with shareholders?",
    "Does it answer plainly when results disappoint?",
    "Is the team stable?",
)
VERDICT_QUESTIONS = BUSINESS_QUESTIONS + MANAGEMENT_QUESTIONS
JUDGMENT_LINE = "**Judgment:**"
BLANK_LINES = re.compile(r"\n\s*\n")


def question_refusals(body: str) -> list[str]:
    """Why the body does not answer the ten questions in order with a judgment after each five."""
    paragraphs = [" ".join(paragraph.split()) for paragraph in BLANK_LINES.split(body)]
    places = _question_places(paragraphs)
    missing = [f'the body lacks the question "{question}"; open a paragraph with it in bold'
               for question in VERDICT_QUESTIONS if question not in places]
    present = [question for question in VERDICT_QUESTIONS if question in places]
    disordered = [f'the questions are out of order; "{earlier}" must come before "{later}"'
                  for earlier, later in pairwise(present) if places[earlier] > places[later]]
    return [*missing, *disordered, *_missing_judgments(paragraphs, places)]


def _question_places(paragraphs: list[str]) -> dict[str, int]:
    places = {}
    for place, paragraph in enumerate(paragraphs):
        for question in VERDICT_QUESTIONS:
            if paragraph.startswith(f"**{question}**"):
                places.setdefault(question, place)
    return places


def _missing_judgments(paragraphs: list[str], places: dict[str, int]) -> list[str]:
    judgments = [place for place, paragraph in enumerate(paragraphs) if paragraph.startswith(JUDGMENT_LINE)]
    business = [places[question] for question in BUSINESS_QUESTIONS if question in places]
    management = [places[question] for question in MANAGEMENT_QUESTIONS if question in places]
    after_business = max(business, default=-1)
    before_management = min(management, default=len(paragraphs))
    first = next((place for place in judgments if after_business < place < before_management), None)
    after_management = max(management, default=after_business if first is None else first)
    second = next((place for place in judgments if place > after_management), None)
    return [f"the body lacks the line {JUDGMENT_LINE} after the {ordinal} question"
            for ordinal, place in (("fifth", first), ("tenth", second)) if place is None]
