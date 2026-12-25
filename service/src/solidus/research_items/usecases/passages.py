import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

READ_LINE_LIMIT = 200
READ_CHARACTER_LIMIT = 30_000
READ_LINE_CHARACTER_LIMIT = 4_000
PASSAGE_CHARACTER_LIMIT = 600
MINIMUM_QUERY_CHARACTERS = 3
DEFAULT_PASSAGE_LIMIT = 20
MAXIMUM_PASSAGE_LIMIT = 50
MATCH_COUNT_LIMIT = 1_000


@dataclass(frozen=True)
class Passage:
    line: int
    text: str
    before: str
    after: str


@dataclass(frozen=True)
class Line:
    number: int
    text: str
    cut: bool


@dataclass(frozen=True)
class Excerpt:
    from_line: int
    to_line: int
    lines: tuple[Line, ...]
    left_out: int


def matching(lines: Sequence[str], phrase: str) -> Iterator[Passage]:
    pattern = re.compile(r"\s+".join(map(re.escape, phrase.split())), re.IGNORECASE)
    for index, line in enumerate(lines):
        found = pattern.search(line)
        if found:
            yield Passage(
                index + 1,
                _window(line, found),
                lines[index - 1][:PASSAGE_CHARACTER_LIMIT] if index else "",
                lines[index + 1][:PASSAGE_CHARACTER_LIMIT] if index + 1 < len(lines) else "",
            )


def bounded(lines: Sequence[str], from_line: int, to_line: int | None) -> Excerpt:
    asked_end = from_line + READ_LINE_LIMIT - 1 if to_line is None else to_line
    end = min(asked_end, len(lines))
    kept: list[Line] = []
    characters = 0
    for number in range(from_line, min(end, from_line + READ_LINE_LIMIT - 1) + 1):
        line = lines[number - 1]
        text = line[:READ_LINE_CHARACTER_LIMIT]
        characters += len(text)
        if characters > READ_CHARACTER_LIMIT:
            break
        kept.append(Line(number, text, len(line) > len(text)))
    last = from_line + len(kept) - 1
    return Excerpt(from_line, last, tuple(kept), max(end - last, 0))


def _window(line: str, found: re.Match[str]) -> str:
    if found.end() <= PASSAGE_CHARACTER_LIMIT:
        return line[:PASSAGE_CHARACTER_LIMIT]
    margin = max(PASSAGE_CHARACTER_LIMIT - len(found[0]), 0) // 2
    start = min(found.start() - margin, max(len(line) - PASSAGE_CHARACTER_LIMIT, 0))
    return line[start:start + PASSAGE_CHARACTER_LIMIT]
