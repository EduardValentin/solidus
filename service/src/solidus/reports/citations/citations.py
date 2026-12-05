import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal

from solidus.reports.tables.facade import Figure
from solidus.kernel.facade import (
    alternatives,
    CURRENCY_SYMBOLS,
    MAGNITUDE,
    magnitude,
    SCALE_ABBREVIATIONS,
    SCALE_TOKENS,
    SCALE_WORDS,
    SCALES,
)

CURRENCY, PER_SHARE, PERCENT, SCALED = "currency", "per_share", "percent", "scaled"
UNREADABLE, AMBIGUOUS, UNMARKED = "unreadable", "ambiguous", "unmarked"
AGREEING_UNITS = {
    CURRENCY: frozenset({"USD"}),
    PER_SHARE: frozenset({"USD per share"}),
    PERCENT: frozenset({"percent"}),
    SCALED: frozenset({"USD", "shares", "count"}),
    UNREADABLE: frozenset(),
    AMBIGUOUS: frozenset(),
    UNMARKED: frozenset(),
}
PER_SHARE_DECIMALS = 2
TRILLION = 1_000_000_000_000
TRILLION_WORDS = ("trillion", "trillions")
TRILLION_ABBREVIATIONS = ("t", "tn", "trn")
SCALE_FACTORS = {**{token: SCALES[name] for token, name in SCALE_TOKENS.items()},
                 **dict.fromkeys((*TRILLION_WORDS, *TRILLION_ABBREVIATIONS), TRILLION)}
UNREADABLE_SCALE_STEMS = ("bil", "bn", "mil", "mn", "mm", "ml", "tril", "trn", "tn", "thou")
FRONT_MATTER_FENCE = "---"
FRONT_MATTER_ENDS = ("---", "...")

_BREAK, _HEADING, _TABLE_ROW, _LIST_ITEM, _PROSE = "break", "heading", "table row", "list item", "prose"
_PERCENT_SIGN, _SCALE, _PER_SHARE_MARK, _UNREAD_SCALE = "percent sign", "scale", "per-share mark", "unread scale"

_FENCE = re.compile(r" {0,3}(?P<fence>`{3,}|~{3,})")
_QUOTE_MARKS = re.compile(r"^ {0,3}(?:> ?)+")
_BLANK_OR_RULE = re.compile("[\\s=*_\u200b\u200c\u200d\ufeff\u00ad-]*")
_LINE_ROLES = (
    (_HEADING, re.compile(r"\s*#")),
    (_TABLE_ROW, re.compile(r"\s*\|")),
    (_LIST_ITEM, re.compile(r"\s*(?:[-*+]|\d+[.)])\s")),
)
_WEB_ADDRESS = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_INVISIBLE = re.compile("[\u200b\u200c\u200d\ufeff\u00ad]")
_AS_HYPHEN = str.maketrans({"\u2212": "-", "\u2010": "-", "\u2011": "-"})
_EMPHASIS = re.compile(r"[*_]+")
_WHITESPACE = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"[.!?] (?=\S)")
_SHARE = r"(?:(?:diluted|basic|common|ordinary) )?share\b"
_PER_SHARE_WORDS = re.compile(rf"\b(?:per {_SHARE}|eps|dividends?)\b", re.IGNORECASE)

_CURRENCY = rf"[{re.escape(CURRENCY_SYMBOLS)}] ?"
_SEPARATOR = r"(?: |[-‒–—])?"
_END_OF_WORD = r"(?![^\W\d_¹²³⁰-⁹])"
_NUMBER = re.compile(
    rf"(?P<currency>{_CURRENCY})?(?<![\w.])(?<!\d,)"
    rf"(?:\((?P<inner_currency>{_CURRENCY})?(?P<bracketed>{MAGNITUDE})\)|(?P<plain>{MAGNITUDE})(?!\d|[.,]\d))")
_YEAR = re.compile(r"(?:19|20)\d\d")
_PERCENT = re.compile(r" ?%|[ -]?per ?cent\b", re.IGNORECASE)
_SCALE_WORD = re.compile(
    rf"(?:{_SEPARATOR}(?P<spaced>{alternatives(t for t in SCALE_FACTORS if len(t) > 1)})"
    rf"|(?P<touching>{alternatives(t for t in SCALE_FACTORS if len(t) == 1)})){_END_OF_WORD}", re.IGNORECASE)
_PER_SHARE = re.compile(rf" (?:per|a) {_SHARE}", re.IGNORECASE)
_WORD = re.compile(rf"{_SEPARATOR}(?P<word>[^\W\d_]+)")
_JOINER = re.compile(r" ?, ?(?:(?:and|or) )?| (?:and|or|to) | ?[-–] ?|—", re.IGNORECASE)
_RANGE_JOINER = re.compile(r" to | ?[-–] ?|—", re.IGNORECASE)
_CELL_SEPARATOR = re.compile(r"(?<!\\)\|")
_BRACKETED = re.compile(r"\([^()]*\)")
_BARE_NUMBER = re.compile(rf"[-+]?(?:(?P<plain>{MAGNITUDE})|\((?P<bracketed>{MAGNITUDE})\))")
_SCALE_LETTERS = "".join(token.upper() for token in (*SCALE_ABBREVIATIONS, *TRILLION_ABBREVIATIONS) if len(token) == 1)
_IN_A_BRACKET = r"\([^()]*\b(?:{})\b[^()]*\)"
_UNIT_WORDING = re.compile(
    rf"[{re.escape(CURRENCY_SYMBOLS)}%]|\bper ?cent\b|\b(?:{alternatives((*SCALE_WORDS, *TRILLION_WORDS))})\b"
    rf"|{_IN_A_BRACKET.format(alternatives(t for t in (*SCALE_ABBREVIATIONS, *TRILLION_ABBREVIATIONS) if len(t) > 1))}"
    rf"|{_IN_A_BRACKET.format(r'U\.?S\.? dollars?|percentages?')}"
    rf"|\(\s*(?-i:[{_SCALE_LETTERS}])\s*\)", re.IGNORECASE)


@dataclass(frozen=True)
class CitedFigure:
    line: int
    text: str
    number: Decimal
    decimals: int
    scale: int | None
    kind: str
    per_share_sentence: bool = False


def cited_figures(lines: Iterable[tuple[int, str]]) -> list[CitedFigure]:
    numbered = list(lines)
    hidden = _front_matter(numbered)
    hidden |= _fenced_code(numbered, len(hidden))
    return [figure for paragraph in _paragraphs(numbered, hidden) for figure in _figures_in(paragraph)]


def supports(figure: Figure, cited: CitedFigure) -> bool:
    if figure.unit not in _agreeing_units(cited):
        return False
    shown = abs(Decimal(str(figure.value))) / cited.scale
    return abs(shown - cited.number) <= Decimal(5) / 10 ** (cited.decimals + 1)


def _agreeing_units(cited: CitedFigure) -> frozenset[str]:
    if _may_be_a_per_share_amount(cited):
        return AGREEING_UNITS[CURRENCY] | AGREEING_UNITS[PER_SHARE]
    return AGREEING_UNITS[cited.kind]


def _may_be_a_per_share_amount(cited: CitedFigure) -> bool:
    return (cited.kind == CURRENCY and cited.scale == 1 and cited.decimals == PER_SHARE_DECIMALS
            and cited.per_share_sentence)


@dataclass(frozen=True)
class _Paragraph:
    text: str
    line_starts: tuple[tuple[int, int], ...]
    table_header: str | None
    header_row: bool
    table_title: str = ""

    def line_at(self, position: int) -> int:
        return max(start for start in self.line_starts if start[0] <= position)[1]

    def sentence_around(self, position: int) -> str:
        if self.table_header is not None:
            return f"{self.table_header} {self.text}"
        starts = [0, *(end.end() for end in _SENTENCE_END.finditer(self.text) if self.text[end.end()].isupper())]
        start = max(start for start in starts if start <= position)
        stop = min((start for start in starts if start > position), default=len(self.text))
        return self.text[start:stop]


@dataclass(frozen=True)
class _Mark:
    wording: str | None
    end: int
    scale: int | None = None


@dataclass(frozen=True)
class _Number:
    start: int
    end: int
    digits: str
    currency: bool
    mark: _Mark

    @property
    def kind(self) -> str | None:
        if self.mark.wording == _PER_SHARE_MARK:
            return PER_SHARE
        if self.currency:
            return UNREADABLE if self.mark.wording == _UNREAD_SCALE else CURRENCY
        return {_PERCENT_SIGN: PERCENT, _SCALE: SCALED}.get(self.mark.wording)

    @property
    def has_a_scale(self) -> bool:
        return self.mark.wording == _SCALE or self.kind == UNREADABLE

    @property
    def is_a_bare_year(self) -> bool:
        return not self.currency and _YEAR.fullmatch(self.digits) is not None

    @property
    def decimals(self) -> int:
        return len(self.digits.partition(".")[2])


@dataclass(frozen=True)
class _Reading:
    number: _Number
    kind: str | None
    end: int

    @property
    def leaves_a_joined_number_ambiguous(self) -> bool:
        return self.kind == AMBIGUOUS or self.number.has_a_scale

    @property
    def scale(self) -> int | None:
        return None if self.kind in (UNREADABLE, AMBIGUOUS) else self.number.mark.scale or 1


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


def _paragraphs(numbered: list[tuple[int, str]], hidden: set[int]) -> list[_Paragraph]:
    gathered: list[tuple[list[tuple[int, str]], str | None, bool, str]] = []
    prose: list[tuple[int, str]] | None = None
    header: str | None = None
    title = ""
    for index, (number, quoted) in enumerate(numbered):
        text = _QUOTE_MARKS.sub("", quoted)
        role = _BREAK if index in hidden else _role(text)
        follows = index > 0 and numbered[index - 1][0] == number - 1
        if not (follows and role == _PROSE):
            prose = None
        if not (follows and role == _TABLE_ROW):
            header = None
        if role == _TABLE_ROW:
            if header is None:
                title = _title_above(numbered, hidden, index)
            gathered.append(([(number, text)], header or _normalised(text), header is None, title))
            header = header or _normalised(text)
        elif role == _HEADING:
            gathered.append(([(number, text)], None, False, ""))
        elif role in (_LIST_ITEM, _PROSE):
            if prose is None:
                prose = []
                gathered.append((prose, None, False, ""))
            prose.append((number, text))
    return [_paragraph_of(lines, header, header_row, title) for lines, header, header_row, title in gathered]


def _title_above(numbered: list[tuple[int, str]], hidden: set[int], index: int) -> str:
    first = numbered[index][0]
    for back, (number, quoted) in enumerate(reversed(numbered[max(index - 2, 0):index]), start=1):
        text = _QUOTE_MARKS.sub("", quoted)
        role = _role(text)
        if number != first - back or index - back in hidden or role == _TABLE_ROW:
            return ""
        if role != _BREAK:
            return _normalised(text)
    return ""


def _role(text: str) -> str:
    if _BLANK_OR_RULE.fullmatch(text):
        return _BREAK
    return next((role for role, opening in _LINE_ROLES if opening.match(text)), _PROSE)


def _paragraph_of(lines: list[tuple[int, str]], table_header: str | None, header_row: bool,
                  table_title: str) -> _Paragraph:
    text = ""
    line_starts = []
    for number, line in lines:
        words = _normalised(line)
        if words:
            text = f"{text} {words}" if text else words
            line_starts.append((len(text) - len(words), number))
    return _Paragraph(text, tuple(line_starts), table_header, header_row, table_title)


def _normalised(text: str) -> str:
    readable = _INVISIBLE.sub("", _WEB_ADDRESS.sub(" ", text)).translate(_AS_HYPHEN)
    return _WHITESPACE.sub(" ", _EMPHASIS.sub(_unless_between_digits, readable)).strip()


def _unless_between_digits(marks: re.Match) -> str:
    before = marks.string[:marks.start()][-1:]
    after = marks.string[marks.end():][:1]
    return marks[0] if before.isdigit() and after.isdigit() else ""


def _figures_in(paragraph: _Paragraph) -> list[CitedFigure]:
    numbers = _with_range_currency_signs(_numbers_in(paragraph.text), paragraph.text)
    marked = [(reading.number.start,
               CitedFigure(paragraph.line_at(reading.number.start), paragraph.text[reading.number.start:reading.end],
                           magnitude(reading.number.digits), reading.number.decimals, reading.scale, reading.kind,
                           _speaks_of_per_share_amounts(paragraph.sentence_around(reading.number.start))))
              for reading in _readings(numbers, paragraph.text) if reading.kind is not None]
    return [figure for _, figure in sorted([*marked, *_unmarked_cells(paragraph)], key=lambda found: found[0])]


def _unmarked_cells(paragraph: _Paragraph) -> list[tuple[int, CitedFigure]]:
    if paragraph.table_header is None or paragraph.header_row:
        return []
    cells = _cells(paragraph.text)
    if not cells:
        return []
    headings = (*_BRACKETED.findall(paragraph.table_title), paragraph.table_header, cells[0][1])
    if not any(_UNIT_WORDING.search(heading) for heading in headings):
        return []
    found = []
    for start, cell in cells[1:]:
        number = _BARE_NUMBER.fullmatch(cell)
        if number is None or _YEAR.fullmatch(cell):
            continue
        digits = number["plain"] or number["bracketed"]
        found.append((start, CitedFigure(paragraph.line_at(start), cell, magnitude(digits),
                                         len(digits.partition(".")[2]), None, UNMARKED)))
    return found


def _cells(row: str) -> list[tuple[int, str]]:
    bounds = [separator.start() for separator in _CELL_SEPARATOR.finditer(row)]
    if row[bounds[-1] + 1:].strip():
        bounds.append(len(row))
    cells = []
    for left, right in zip(bounds, bounds[1:]):
        raw = row[left + 1:right]
        cells.append((left + 1 + len(raw) - len(raw.lstrip()), raw.strip()))
    return cells


def _speaks_of_per_share_amounts(sentence: str) -> bool:
    return _PER_SHARE_WORDS.search(sentence) is not None


def _numbers_in(text: str) -> list[_Number]:
    return [_Number(match.start(), match.end(), match["bracketed"] or match["plain"],
                    match["currency"] is not None or match["inner_currency"] is not None,
                    _mark_after(text, match.end()))
            for match in _NUMBER.finditer(text)]


def _mark_after(text: str, end: int) -> _Mark:
    if percent := _PERCENT.match(text, end):
        return _Mark(_PERCENT_SIGN, percent.end())
    if scale := _SCALE_WORD.match(text, end):
        return _Mark(_SCALE, scale.end(), SCALE_FACTORS[(scale["spaced"] or scale["touching"]).lower()])
    if per_share := _PER_SHARE.match(text, end):
        return _Mark(_PER_SHARE_MARK, per_share.end())
    if (word := _WORD.match(text, end)) and _begins_like_a_scale(word["word"]):
        return _Mark(_UNREAD_SCALE, word.end())
    return _Mark(None, end)


def _begins_like_a_scale(word: str) -> bool:
    lowered = word.lower()
    return lowered.startswith(UNREADABLE_SCALE_STEMS) or any(token.startswith(lowered) for token in SCALE_FACTORS)


def _with_range_currency_signs(numbers: list[_Number], text: str) -> list[_Number]:
    signed: list[_Number] = []
    for number in numbers:
        if signed and _takes_the_currency_sign(signed[-1], number, text):
            number = replace(number, currency=True)
        signed.append(number)
    return signed


def _takes_the_currency_sign(first: _Number, second: _Number, text: str) -> bool:
    return (first.currency and not second.currency and not second.is_a_bare_year
            and second.mark.wording not in (_PERCENT_SIGN, _PER_SHARE_MARK)
            and _joined(_RANGE_JOINER, first, second, text))


def _readings(numbers: list[_Number], text: str) -> list[_Reading]:
    readings: list[_Reading] = []
    later: _Reading | None = None
    for number in reversed(numbers):
        later = _reading(number, later, text)
        readings.append(later)
    return readings[::-1]


def _reading(number: _Number, later: _Reading | None, text: str) -> _Reading:
    if later is not None and not number.is_a_bare_year and _joined(_JOINER, number, later.number, text):
        if later.leaves_a_joined_number_ambiguous:
            return _Reading(number, AMBIGUOUS, number.end)
        if later.kind == PERCENT and not number.currency:
            return _Reading(number, PERCENT, later.end)
    return _Reading(number, number.kind, number.mark.end)


def _joined(joiner: re.Pattern, first: _Number, second: _Number, text: str) -> bool:
    return joiner.fullmatch(text, first.end, second.start) is not None
