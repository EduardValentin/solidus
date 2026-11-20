import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal

from research_data.aggregate.tables.model import Figure
from research_data.domain.numbers import CURRENCY_SYMBOLS, MAGNITUDE, SCALE_TOKENS, SCALES, alternatives, magnitude

CURRENCY, PER_SHARE, PERCENT, SCALED = "currency", "per_share", "percent", "scaled"
UNREADABLE, AMBIGUOUS = "unreadable", "ambiguous"
AGREEING_UNITS = {
    CURRENCY: frozenset({"USD", "USD per share"}),
    PER_SHARE: frozenset({"USD per share"}),
    PERCENT: frozenset({"percent"}),
    SCALED: frozenset({"USD", "shares", "count"}),
    UNREADABLE: frozenset(),
    AMBIGUOUS: frozenset(),
}
PLAIN_DOLLAR_UNITS = frozenset({"USD"})
PER_SHARE_DECIMALS = 2
TRILLION = 1_000_000_000_000
SCALE_FACTORS = {**{token: SCALES[name] for token, name in SCALE_TOKENS.items()},
                 "trillion": TRILLION, "trillions": TRILLION, "t": TRILLION, "tn": TRILLION, "trn": TRILLION}
UNREADABLE_SCALE_STEMS = ("bil", "bn", "mil", "mn", "mm", "ml", "tril", "trn", "tn", "thou")
FRONT_MATTER_FENCE = "---"
FRONT_MATTER_ENDS = ("---", "...")

_CURRENCY = rf"[{re.escape(CURRENCY_SYMBOLS)}] ?"
_SEPARATOR = r"(?: |[-‒–—])?"
_END_OF_WORD = r"(?![^\W\d_¹²³⁰-⁹])"
_NUMBER = re.compile(
    rf"(?P<currency>{_CURRENCY})?(?<![\w.])(?<!\d,)"
    rf"(?:\((?P<inner_currency>{_CURRENCY})?(?P<bracketed>{MAGNITUDE})\)|(?P<plain>{MAGNITUDE})(?!\d|[.,]\d))")
_PERCENT = re.compile(r" ?%| per ?cent\b", re.IGNORECASE)
_SCALE = re.compile(
    rf"(?:{_SEPARATOR}(?P<spaced>{alternatives(t for t in SCALE_FACTORS if len(t) > 1)})"
    rf"|(?P<touching>{alternatives(t for t in SCALE_FACTORS if len(t) == 1)})){_END_OF_WORD}", re.IGNORECASE)
_WORD = re.compile(rf"{_SEPARATOR}(?P<word>[^\W\d_]+)")
_PER_SHARE = re.compile(r" (?:per|a) (?:(?:diluted|basic) )?share\b", re.IGNORECASE)
_JOINER = re.compile(r" ?, ?(?:(?:and|or) )?| (?:and|or|to) | ?[-–] ?|—", re.IGNORECASE)
_RANGE_JOINER = re.compile(r" to | ?[-–] ?|—", re.IGNORECASE)
_PER_SHARE_WORDS = re.compile(r"\b(?:per share|per diluted share|per basic share|eps|dividends?)\b",
                              re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?](?= |$)")
_YEAR = re.compile(r"(?:19|20)\d\d")
_WEB_ADDRESS = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_EMPHASIS = re.compile(r"\*+|_+")
_AS_HYPHEN = str.maketrans({"\u2212": "-", "\u2010": "-", "\u2011": "-"})
_INVISIBLE = re.compile("[\u200b\u200c\u200d\ufeff\u00ad]")
_WHITESPACE = re.compile(r"\s+")
_FENCE = re.compile(r" {0,3}(?P<fence>`{3,}|~{3,})")
_NOT_A_PARAGRAPH_LINE = re.compile(r"\s*(?:$|\||#|(?:[-*+]|\d+[.)])(?:\s|$))")


@dataclass(frozen=True)
class CitedFigure:
    line: int
    text: str
    number: Decimal
    decimals: int
    scale: int | None
    kind: str
    per_share_sentence: bool = False


@dataclass(frozen=True)
class _Line:
    number: int
    text: str
    continuation: str
    table_header: str | None


@dataclass(frozen=True)
class _Marks:
    end: int
    percent: bool = False
    per_share: bool = False
    scale: int | None = None
    unreadable: bool = False
    ambiguous: bool = False


@dataclass(frozen=True)
class _Token:
    start: int
    digits: str
    currency: bool
    marks: _Marks

    @property
    def marked(self) -> bool:
        return (self.marks.percent or self.marks.per_share or self.marks.unreadable or self.marks.ambiguous
                or self.marks.scale is not None)

    @property
    def kind(self) -> str | None:
        if self.marks.per_share:
            return PER_SHARE
        if self.marks.ambiguous:
            return AMBIGUOUS
        if self.currency:
            return UNREADABLE if self.marks.unreadable else CURRENCY
        if self.marks.percent:
            return PERCENT
        return SCALED if self.marks.scale is not None else None


def cited_figures(lines: Iterable[tuple[int, str]]) -> list[CitedFigure]:
    numbered = list(lines)
    hidden = _front_matter(numbered)
    hidden |= _fenced_code(numbered, len(hidden))
    return [figure for line in _prose_lines(numbered, hidden) for figure in _figures_in(line)]


def supports(figure: Figure, cited: CitedFigure) -> bool:
    if figure.unit not in _agreeing_units(cited):
        return False
    shown = abs(Decimal(str(figure.value))) / cited.scale
    return abs(shown - cited.number) <= Decimal(5) / 10 ** (cited.decimals + 1)


def _agreeing_units(cited: CitedFigure) -> frozenset[str]:
    if cited.kind == CURRENCY and cited.scale == 1 and not (
            cited.per_share_sentence and cited.decimals == PER_SHARE_DECIMALS):
        return PLAIN_DOLLAR_UNITS
    return AGREEING_UNITS[cited.kind]


def _prose_lines(numbered: list[tuple[int, str]], hidden: set[int]) -> list[_Line]:
    prose = []
    header: str | None = None
    for index, (number, text) in enumerate(numbered):
        if index in hidden:
            header = None
            continue
        follows = index > 0 and index - 1 not in hidden and numbered[index - 1][0] == number - 1
        is_row = text.lstrip().startswith("|")
        header = (header if follows and header is not None else _normalised(text)) if is_row else None
        prose.append(_Line(number, _normalised(text), _continuation(numbered, hidden, index), header))
    return prose


def _continuation(numbered: list[tuple[int, str]], hidden: set[int], index: int) -> str:
    following = index + 1
    if following >= len(numbered) or following in hidden or numbered[following][0] != numbered[index][0] + 1:
        return ""
    text = numbered[following][1]
    return "" if _NOT_A_PARAGRAPH_LINE.match(text) else _normalised(text)


def _normalised(text: str) -> str:
    visible = _INVISIBLE.sub("", _WEB_ADDRESS.sub(" ", text).translate(_AS_HYPHEN))
    return _WHITESPACE.sub(" ", _EMPHASIS.sub(lambda mark: mark[0] if _joins_two_words(mark) else "", visible))


def _joins_two_words(mark: re.Match) -> bool:
    before = mark.string[mark.start() - 1:mark.start()]
    after = mark.string[mark.end():mark.end() + 1]
    joined = str.isdigit if mark[0][0] == "*" else str.isalnum
    return before != "" and after != "" and joined(before) and joined(after)


def _figures_in(line: _Line) -> list[CitedFigure]:
    text = f"{line.text} {line.continuation}" if line.continuation else line.text
    tokens = [_Token(match.start(), match["bracketed"] or match["plain"],
                     match["currency"] is not None or match["inner_currency"] is not None,
                     _marks(text, match.end(), match["currency"] is not None or match["inner_currency"] is not None))
              for match in _NUMBER.finditer(text)]
    for index in range(1, len(tokens)):
        if _continues_a_range(tokens[index - 1], tokens[index], text):
            tokens[index] = replace(tokens[index], currency=True)
    for index in reversed(range(len(tokens) - 1)):
        first, second = tokens[index], tokens[index + 1]
        if not _joined(first, second, text):
            continue
        if _could_be_per_share(line, first, second):
            tokens[index] = replace(first, marks=replace(first.marks, ambiguous=True))
        else:
            tokens[index] = replace(first, marks=second.marks)
    return [CitedFigure(line.number, text[token.start:token.marks.end], magnitude(token.digits),
                        _decimals(token), None if token.kind in (UNREADABLE, AMBIGUOUS) else token.marks.scale or 1,
                        token.kind, _speaks_of_per_share_amounts(line, token.start))
            for token in tokens if token.kind is not None and token.start < len(line.text)]


def _decimals(token: _Token) -> int:
    return len(token.digits.partition(".")[2])


def _continues_a_range(first: _Token, second: _Token, text: str) -> bool:
    if not first.currency or second.currency or second.marked or _YEAR.fullmatch(second.digits):
        return False
    joiner = _RANGE_JOINER.match(text, first.marks.end)
    return joiner is not None and joiner.end() == second.start


def _could_be_per_share(line: _Line, first: _Token, second: _Token) -> bool:
    return (first.currency and second.marks.scale is not None and _decimals(first) == PER_SHARE_DECIMALS
            and _speaks_of_per_share_amounts(line, first.start))


def _speaks_of_per_share_amounts(line: _Line, position: int) -> bool:
    if line.table_header is not None:
        return _PER_SHARE_WORDS.search(f"{line.table_header} {line.text}") is not None
    ends = [end.end() for end in _SENTENCE_END.finditer(line.text)]
    start = max((end for end in ends if end <= position), default=0)
    stop = min((end for end in ends if end > position), default=len(line.text))
    return _PER_SHARE_WORDS.search(line.text, start, stop) is not None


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
    lowered = word.lower()
    return lowered.startswith(UNREADABLE_SCALE_STEMS) or any(token.startswith(lowered) for token in SCALE_FACTORS)


def _joined(first: _Token, second: _Token, text: str) -> bool:
    if first.marked or not second.marked:
        return False
    if not first.currency and _YEAR.fullmatch(first.digits):
        return False
    joiner = _JOINER.match(text, first.marks.end)
    return joiner is not None and joiner.end() == second.start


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
