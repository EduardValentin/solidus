import re
from collections.abc import Iterator

from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.panel_references import words_in_line

EXCLUDED_PHRASES = ("position size", "sell trigger", "watch list", "buy zone", "margin of safety",
                    "conviction", "consensus", "reverse DCF", "probability", "price target",
                    "analyst estimate")
DELIMITER_ROW = re.compile(r"(?=.*\|)(?=.*-)[|:\- \t]+")
ATX_HEADING = re.compile(r" {0,3}#{1,6} ")
UNDERLINE = re.compile(r" {0,3}(=+|-+)[ \t]*")
EXCLUDED = tuple(
    (phrase, re.compile(rf"(?<!\w){r'\s+'.join(map(re.escape, phrase.split()))}(?!\w)", re.IGNORECASE))
    for phrase in EXCLUDED_PHRASES)


def _is_table_line(line: str) -> bool:
    stripped = line.strip()
    return (stripped.startswith("|") and stripped.endswith("|")) or DELIMITER_ROW.fullmatch(stripped) is not None


def _is_text_line(line: str) -> bool:
    return bool(line.strip()) and not (
        _is_table_line(line) or ATX_HEADING.match(line) or UNDERLINE.fullmatch(line))


def _table_findings(lines: list[str]) -> Iterator[Finding]:
    inside = False
    for number, line in enumerate(lines, start=1):
        if _is_table_line(line) and not inside:
            yield Finding("table", number, "a section holds no table; a table is shown by a panel")
        inside = _is_table_line(line)


def _heading_findings(lines: list[str]) -> Iterator[Finding]:
    for number, (above, line) in enumerate(zip(["", *lines], lines), start=1):
        if ATX_HEADING.match(line) or (UNDERLINE.fullmatch(line) and _is_text_line(above)):
            yield Finding("heading", number, "a section holds no heading")


def _excluded_findings(text: str) -> Iterator[Finding]:
    for phrase, pattern in EXCLUDED:
        for found in pattern.finditer(text):
            line = text.count("\n", 0, found.start()) + 1
            yield Finding("excluded_phrase", line, f'"{phrase}" is excluded; say it without that term')


def _length_findings(lines: list[str], word_limit: int) -> Iterator[Finding]:
    words_by_line = [words_in_line(line) for line in lines]
    total = sum(words_by_line)
    if total <= word_limit:
        return
    seen = 0
    for number, words in enumerate(words_by_line, start=1):
        seen += words
        if seen > word_limit:
            yield Finding("too_long", number, f"{total} words; the limit is {word_limit}")
            return


def prose_findings(text: str, word_limit: int) -> tuple[Finding, ...]:
    lines = text.splitlines()
    found = [*_table_findings(lines), *_heading_findings(lines), *_excluded_findings("\n".join(lines)),
             *_length_findings(lines, word_limit)]
    return tuple(sorted(found, key=lambda finding: finding.line))
