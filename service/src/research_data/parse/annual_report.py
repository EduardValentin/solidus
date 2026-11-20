import re

from research_data.parse.html_text import html_to_text

SECTION_HEADINGS = (
    ("business", re.compile(r"item\s*1\b\.?\s*business", re.I)),
    ("risk_factors", re.compile(r"item\s*1a\b\.?\s*risk\s*factors", re.I)),
    ("management_discussion", re.compile(r"item\s*7\b\.?\s*management", re.I)),
    ("market_risk", re.compile(r"item\s*7a\b", re.I)),
)
ANY_ITEM_HEADING = re.compile(r"item\s*\d+[a-z]?\b", re.I)
NOTES_HEADING = re.compile(
    r"notes\s+to\s+(?:the\s+)?(?:(?:condensed|consolidated)\s+)*financial\s+statements"
    r"(?P<continued>\s*(?:\(\s*continued\s*\)|[-–—,]\s*continued))?",
    re.I,
)
SIGNATURES = "SIGNATURES"
MINIMUM_NOTES_WORDS = 200


def split_annual_report(html: bytes) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    notes: list[str] = []
    current: list[str] | None = None
    in_notes = False
    for paragraph in html_to_text(html).split("\n\n"):
        notes_heading = NOTES_HEADING.fullmatch(paragraph.strip().rstrip(".").strip())
        heading = _heading(paragraph)
        if notes_heading is not None:
            if notes_heading["continued"] is None:
                notes, in_notes, current = [], True, None
        elif heading is not None:
            current, in_notes = sections.setdefault(heading, []), False
        elif ANY_ITEM_HEADING.match(paragraph) or paragraph == SIGNATURES:
            current, in_notes = None, False
        elif in_notes:
            notes.append(paragraph)
        elif current is not None:
            current.append(paragraph)
    if len(" ".join(notes).split()) >= MINIMUM_NOTES_WORDS:
        sections["notes"] = notes
    return {name: "\n\n".join(paragraphs) for name, paragraphs in sections.items() if paragraphs}


def _heading(paragraph: str) -> str | None:
    return next((name for name, pattern in SECTION_HEADINGS if pattern.match(paragraph)), None)
