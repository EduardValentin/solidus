import re

from research_data.parse.html_text import html_to_text

SECTION_HEADINGS = (
    ("business", re.compile(r"item\s*1\b\.?\s*business", re.I)),
    ("risk_factors", re.compile(r"item\s*1a\b\.?\s*risk\s*factors", re.I)),
    ("management_discussion", re.compile(r"item\s*7\b\.?\s*management", re.I)),
    ("market_risk", re.compile(r"item\s*7a\b", re.I)),
)
ANY_ITEM_HEADING = re.compile(r"item\s*\d+[a-z]?\b", re.I)
NOTES_HEADING = re.compile(r"notes\s+to\s+(?:the\s+)?(?:(?:consolidated|condensed)\s+)*financial\s+statements", re.I)
SIGNATURES = "SIGNATURES"


def split_annual_report(html: bytes) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    for paragraph in html_to_text(html).split("\n\n"):
        heading = _heading(paragraph)
        if heading is not None:
            current = sections.setdefault(heading, [])
        elif ANY_ITEM_HEADING.match(paragraph) or paragraph == SIGNATURES:
            current = None
        elif current is not None:
            current.append(paragraph)
    return {name: "\n\n".join(paragraphs) for name, paragraphs in sections.items() if paragraphs}


def _heading(paragraph: str) -> str | None:
    if NOTES_HEADING.fullmatch(paragraph):
        return "notes"
    return next((name for name, pattern in SECTION_HEADINGS if pattern.match(paragraph)), None)
