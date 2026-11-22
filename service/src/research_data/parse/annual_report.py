import re
from collections import Counter

from research_data.parse.html_text import html_to_text

LABEL_TITLE_SEPARATOR = r"[\s.:|\-\u2013\u2014]*"
SECTION_HEADINGS = tuple(
    (name, re.compile(rf"item\s*{label}\b{LABEL_TITLE_SEPARATOR}{title}", re.I))
    for name, label, title in (
        ("business", "1", "business"),
        ("risk_factors", "1a", r"risk\s*factors"),
        ("management_discussion", "7", "management"),
        ("market_risk", "7a", ""),
    )
)
ANY_ITEM_HEADING = re.compile(r"item\s*\d+[a-z]?\b", re.I)
NOTES_HEADING = re.compile(
    r"notes\s+to\s+(?:the\s+)?(?:(?:condensed|consolidated)\s+)*financial\s+statements"
    r"(?P<continued>\s*(?:\(\s*continued\s*\)|[-–—,]\s*continued))?",
    re.I,
)
BARE_LABEL = re.compile(r"item\s*\d+[a-z]?|part\s+[ivx]+", re.I)
RUNNING_HEADER_REPEATS = 3
SIGNATURES = "SIGNATURES"
MINIMUM_NOTES_WORDS = 200


def split_annual_report(html: bytes) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    runs: list[list[str]] = []
    current: list[str] | None = None
    run: list[str] | None = None
    paragraphs = html_to_text(html).split("\n\n")
    labels = Counter(label for paragraph in paragraphs if (label := _bare_label(paragraph)))
    running_headers = {label for label, count in labels.items() if count >= RUNNING_HEADER_REPEATS}
    for paragraph in paragraphs:
        if _bare_label(paragraph) in running_headers:
            continue
        notes_heading = NOTES_HEADING.fullmatch(paragraph.strip().rstrip(".").strip())
        heading = _heading(paragraph)
        if notes_heading is not None:
            if run is None and notes_heading["continued"] is None:
                run, current = [], None
                runs.append(run)
        elif heading is not None:
            current, run = sections.setdefault(heading, []), None
        elif ANY_ITEM_HEADING.match(paragraph) or paragraph == SIGNATURES:
            current, run = None, None
        elif run is not None:
            run.append(paragraph)
        elif current is not None:
            current.append(paragraph)
    notes = max(runs, key=_words, default=[])
    if _words(notes) >= MINIMUM_NOTES_WORDS:
        sections["notes"] = notes
    return {name: "\n\n".join(paragraphs) for name, paragraphs in sections.items() if paragraphs}


def _bare_label(paragraph: str) -> str | None:
    text = " ".join(paragraph.split()).rstrip(".").strip()
    return text.casefold() if BARE_LABEL.fullmatch(text) else None


def _words(paragraphs: list[str]) -> int:
    return len(" ".join(paragraphs).split())


def _heading(paragraph: str) -> str | None:
    if len(ANY_ITEM_HEADING.findall(paragraph)) > 1:
        return None
    one_line = " ".join(paragraph.split("\n"))
    return next((name for name, pattern in SECTION_HEADINGS if pattern.match(one_line)), None)
