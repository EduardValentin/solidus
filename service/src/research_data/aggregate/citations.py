import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal

from research_data.aggregate.tables.model import Figure
from research_data.domain.numbers import (
    CURRENCY_SYMBOLS, END_OF_TOKEN, MAGNITUDE, SCALE_ABBREVIATIONS, SCALE_WORDS, SCALES, alternatives, magnitude,
    scale_of,
)

CURRENCY, PER_SHARE, PERCENT, SCALED = "currency", "per_share", "percent", "scaled"
AGREEING_UNITS = {
    CURRENCY: frozenset({"USD", "USD per share"}),
    PER_SHARE: frozenset({"USD per share"}),
    PERCENT: frozenset({"percent"}),
    SCALED: frozenset({"USD", "shares", "count"}),
}
FRONT_MATTER_FENCE = "---"
FRONT_MATTER_ENDS = ("---", "...")

_SPACE = r"[  ]"
_NUMBER = re.compile(
    rf"(?P<currency>[{re.escape(CURRENCY_SYMBOLS)}]{_SPACE}?)?(?<![\w.])(?<!\d,)(?P<digits>{MAGNITUDE})(?!\d|[.,]\d)")
_PERCENT = re.compile(rf"{_SPACE}?%|{_SPACE}+percent\b", re.IGNORECASE)
_SCALE = re.compile(
    rf"(?:{_SPACE}?(?P<word>{alternatives(SCALE_WORDS)})|(?P<abbreviation>{alternatives(SCALE_ABBREVIATIONS)}))"
    rf"{END_OF_TOKEN}", re.IGNORECASE)
_PER_SHARE = re.compile(rf"{_SPACE}+(?:per|a){_SPACE}+(?:(?:diluted|basic){_SPACE}+)?share\b", re.IGNORECASE)
_RANGE = re.compile(rf"{_SPACE}+to{_SPACE}+|{_SPACE}*[-–]{_SPACE}*", re.IGNORECASE)
_YEAR = re.compile(r"(?:19|20)\d\d")
_WEB_ADDRESS = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_FENCE = re.compile(r" {0,3}(?P<fence>`{3,}|~{3,})")


@dataclass(frozen=True)
class CitedFigure:
    line: int
    text: str
    number: Decimal
    decimals: int
    scale: int
    kind: str


@dataclass(frozen=True)
class _Marks:
    end: int
    percent: bool = False
    per_share: bool = False
    scale: int | None = None


@dataclass(frozen=True)
class _Token:
    start: int
    digits: str
    currency: bool
    marks: _Marks

    @property
    def marked(self) -> bool:
        return self.marks.percent or self.marks.per_share or self.marks.scale is not None

    @property
    def kind(self) -> str | None:
        if self.marks.per_share:
            return PER_SHARE
        if self.currency:
            return CURRENCY
        if self.marks.percent:
            return PERCENT
        return SCALED if self.marks.scale is not None else None


def cited_figures(lines: Iterable[tuple[int, str]]) -> list[CitedFigure]:
    numbered = list(lines)
    hidden = _front_matter(numbered)
    hidden |= _fenced_code(numbered, len(hidden))
    return [figure for index, (line, text) in enumerate(numbered) if index not in hidden
            for figure in _figures_in(line, _WEB_ADDRESS.sub(" ", text))]


def supports(figure: Figure, cited: CitedFigure) -> bool:
    if figure.unit not in AGREEING_UNITS[cited.kind]:
        return False
    shown = abs(Decimal(str(figure.value))) / cited.scale
    return abs(shown - cited.number) <= Decimal(5) / 10 ** (cited.decimals + 1)


def _figures_in(line: int, text: str) -> list[CitedFigure]:
    tokens = [_Token(match.start(), match["digits"], match["currency"] is not None, _marks(text, match.end()))
              for match in _NUMBER.finditer(text)]
    for index in reversed(range(len(tokens) - 1)):
        if _starts_a_range(tokens[index], tokens[index + 1], text):
            tokens[index] = replace(tokens[index], marks=tokens[index + 1].marks)
    return [CitedFigure(line, text[token.start:token.marks.end], magnitude(token.digits),
                        len(token.digits.partition(".")[2]), token.marks.scale or 1, token.kind)
            for token in tokens if token.kind is not None]


def _marks(text: str, end: int) -> _Marks:
    if percent := _PERCENT.match(text, end):
        return _Marks(percent.end(), percent=True)
    if scale := _SCALE.match(text, end):
        return _Marks(scale.end(), scale=SCALES[scale_of(scale["word"] or scale["abbreviation"])])
    if per_share := _PER_SHARE.match(text, end):
        return _Marks(per_share.end(), per_share=True)
    return _Marks(end)


def _starts_a_range(first: _Token, second: _Token, text: str) -> bool:
    if first.marked or not second.marked:
        return False
    if not first.currency and _YEAR.fullmatch(first.digits):
        return False
    connector = _RANGE.match(text, first.marks.end)
    return connector is not None and connector.end() == second.start


def _front_matter(lines: list[tuple[int, str]]) -> set[int]:
    if not lines or lines[0][0] != 1 or lines[0][1].rstrip() != FRONT_MATTER_FENCE:
        return set()
    end = next((index for index, (_, text) in enumerate(lines[1:], start=1)
                if text.rstrip() in FRONT_MATTER_ENDS), None)
    return set() if end is None else set(range(end + 1))


def _fenced_code(lines: list[tuple[int, str]], start: int) -> set[int]:
    hidden: set[int] = set()
    opening: tuple[int, str] | None = None
    for index, (_, text) in enumerate(lines[start:], start=start):
        fence = _FENCE.match(text)
        if fence is None:
            continue
        rest = text[fence.end():]
        if opening is None and not (fence["fence"][0] == "`" and "`" in rest):
            opening = index, fence["fence"]
        elif (opening is not None and fence["fence"][0] == opening[1][0] and len(fence["fence"]) >= len(opening[1])
              and not rest.strip()):
            hidden.update(range(opening[0], index + 1))
            opening = None
    return hidden
