import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal

from research_data.aggregate.tables.model import Figure
from research_data.domain.numbers import CURRENCY_SYMBOLS, MAGNITUDE, SCALE_TOKENS, SCALES, alternatives, magnitude

CURRENCY, PER_SHARE, PERCENT, SCALED, UNREADABLE = "currency", "per_share", "percent", "scaled", "unreadable"
AGREEING_UNITS = {
    CURRENCY: frozenset({"USD", "USD per share"}),
    PER_SHARE: frozenset({"USD per share"}),
    PERCENT: frozenset({"percent"}),
    SCALED: frozenset({"USD", "shares", "count"}),
    UNREADABLE: frozenset(),
}
TRILLION = 1_000_000_000_000
SCALE_FACTORS = {**{token: SCALES[name] for token, name in SCALE_TOKENS.items()},
                 "trillion": TRILLION, "trillions": TRILLION, "tn": TRILLION, "trn": TRILLION}
FRONT_MATTER_FENCE = "---"
FRONT_MATTER_ENDS = ("---", "...")

_SPACE = r"[  ]"
_SPACE_OR_HYPHEN = r"[  -]"
_END_OF_WORD = r"(?![^\W\d_¹²³⁰-⁹])"
_NUMBER = re.compile(
    rf"(?P<currency>[{re.escape(CURRENCY_SYMBOLS)}]{_SPACE}?)?(?<![\w.])(?<!\d,)"
    rf"(?:\((?P<bracketed>{MAGNITUDE})\)|(?P<plain>{MAGNITUDE})(?!\d|[.,]\d))")
_PERCENT = re.compile(rf"{_SPACE}?%|{_SPACE}+per{_SPACE}?cent\b", re.IGNORECASE)
_SCALE = re.compile(
    rf"(?:{_SPACE_OR_HYPHEN}?(?P<spaced>{alternatives(t for t in SCALE_FACTORS if len(t) > 1)})"
    rf"|(?P<touching>{alternatives(t for t in SCALE_FACTORS if len(t) == 1)})){_END_OF_WORD}", re.IGNORECASE)
_WORD = re.compile(rf"{_SPACE_OR_HYPHEN}?(?P<word>[^\W\d_]+)")
_PER_SHARE = re.compile(rf"{_SPACE}+(?:per|a){_SPACE}+(?:(?:diluted|basic){_SPACE}+)?share\b", re.IGNORECASE)
_RANGE = re.compile(rf"{_SPACE}+to{_SPACE}+|{_SPACE}*[-–—]{_SPACE}*", re.IGNORECASE)
_BETWEEN = re.compile(rf"\bbetween{_SPACE}+\Z", re.IGNORECASE)
_AND = re.compile(rf"{_SPACE}+and{_SPACE}+", re.IGNORECASE)
_YEAR = re.compile(r"(?:19|20)\d\d")
_WEB_ADDRESS = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_FENCE = re.compile(r" {0,3}(?P<fence>`{3,}|~{3,})")


@dataclass(frozen=True)
class CitedFigure:
    line: int
    text: str
    number: Decimal
    decimals: int
    scale: int | None
    kind: str


@dataclass(frozen=True)
class _Marks:
    end: int
    percent: bool = False
    per_share: bool = False
    scale: int | None = None
    unreadable: bool = False


@dataclass(frozen=True)
class _Token:
    start: int
    digits: str
    currency: bool
    marks: _Marks

    @property
    def marked(self) -> bool:
        return (self.marks.percent or self.marks.per_share or self.marks.unreadable
                or self.marks.scale is not None)

    @property
    def kind(self) -> str | None:
        if self.marks.per_share:
            return PER_SHARE
        if self.currency:
            return UNREADABLE if self.marks.unreadable else CURRENCY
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
    tokens = [_Token(match.start(), match["bracketed"] or match["plain"], match["currency"] is not None,
                     _marks(text, match.end(), match["currency"] is not None))
              for match in _NUMBER.finditer(text)]
    for index in reversed(range(len(tokens) - 1)):
        if _starts_a_range(tokens[index], tokens[index + 1], text):
            tokens[index] = replace(tokens[index], marks=tokens[index + 1].marks)
    return [CitedFigure(line, text[token.start:token.marks.end], magnitude(token.digits),
                        len(token.digits.partition(".")[2]),
                        None if token.marks.unreadable else token.marks.scale or 1, token.kind)
            for token in tokens if token.kind is not None]


def _marks(text: str, end: int, currency: bool) -> _Marks:
    if percent := _PERCENT.match(text, end):
        return _Marks(percent.end(), percent=True)
    if scale := _SCALE.match(text, end):
        return _Marks(scale.end(), scale=SCALE_FACTORS[(scale["spaced"] or scale["touching"]).lower()])
    if per_share := _PER_SHARE.match(text, end):
        return _Marks(per_share.end(), per_share=True)
    if currency and (word := _WORD.match(text, end)) and _begins_like_a_scale(word["word"]):
        return _Marks(word.end(), unreadable=True)
    return _Marks(end)


def _begins_like_a_scale(word: str) -> bool:
    return any(token.startswith(word.lower()) for token in SCALE_FACTORS)


def _starts_a_range(first: _Token, second: _Token, text: str) -> bool:
    if first.marked or not second.marked:
        return False
    if not first.currency and _YEAR.fullmatch(first.digits):
        return False
    connector = _RANGE.match(text, first.marks.end)
    if connector is None and _BETWEEN.search(text, 0, first.start):
        connector = _AND.match(text, first.marks.end)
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
