import re
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal

from solidus.kernel.facade import (
    alternatives,
    CURRENCY_SYMBOLS,
    END_OF_TOKEN,
    MAGNITUDE,
    magnitude,
    scale_of,
    SCALE_TOKENS,
    SCALES,
)

MINIMUM_PASSAGE_LENGTH = 20
MINIMUM_SCALE_PASSAGE_LENGTH = 10
MAXIMUM_PASSAGE_OCCURRENCES = 1_000
TABLE_CELL_SEPARATOR = " | "
CURRENCY_PREFIX_LETTERS = 3
SPACED_CURRENCY_CODES = frozenset({"US", "USD", "CA", "CAD", "AU", "AUD", "HK", "HKD", "NZ", "NZD"})
PLAIN_AMOUNT_UNITS = ("USD", "count")
POSITIVE, NEGATIVE, EITHER = "positive", "negative", "either"
DASHES = "-−–"
_NUMBER = re.compile(rf"[-−]?(?P<signed>{MAGNITUDE})|\((?P<bracketed>{MAGNITUDE})\)")
_SCALE_WORDS = {
    "thousands": re.compile(r"\bthousands?\b", re.IGNORECASE | re.ASCII),
    "millions": re.compile(r"\bmillions?\b", re.IGNORECASE | re.ASCII),
    "billions": re.compile(r"\bbillions?\b", re.IGNORECASE | re.ASCII),
}
_SCALE_TOKEN = rf"(?P<token>{alternatives(SCALE_TOKENS)}){END_OF_TOKEN}"
_SCALE_AFTER_NUMBER = re.compile(rf"[ -]?{_SCALE_TOKEN}", re.IGNORECASE | re.ASCII)
_SCALE_IN_BRACKETS = re.compile(_SCALE_TOKEN, re.IGNORECASE | re.ASCII)
_TABLE_HEADING = re.compile(
    r"\bin (?P<in>thousands|millions|billions)\b"
    r"|\b(?P<of>thousands|millions|billions) of (?:\S+ ){0,2}(?:dollars|shares)\b",
    re.IGNORECASE | re.ASCII)


@dataclass(frozen=True)
class QuotedFigure:
    number_as_written: str
    scale: str
    unit: str
    passage: str
    scale_passage: str | None = None


@dataclass(frozen=True)
class _Number:
    written: str
    digits: str
    negative: bool

    @property
    def value(self) -> Decimal:
        value = magnitude(self.digits)
        return -value if self.negative else value


@dataclass(frozen=True)
class _Claim:
    number: _Number
    scale: str
    passage: str
    scale_passage: str | None
    mentioned_scales: tuple[str, ...]
    table_scales: tuple[str, ...]


def normalise(text: str) -> str:
    return " ".join(text.split())


def figure_value(quote: QuotedFigure) -> float:
    number = _parse_number(quote.number_as_written)
    assert number is not None
    return float(number.value * SCALES[quote.scale])


def quote_refusal(quote: QuotedFigure, text: str) -> str | None:
    number = _parse_number(quote.number_as_written)
    if number is None:
        return f"{quote.number_as_written} is not a number"
    return _quote_refusal(number, quote, normalise(text))


def _parse_number(number_as_written: str) -> _Number | None:
    match = _NUMBER.fullmatch(number_as_written)
    if match is None:
        return None
    negative = match["bracketed"] is not None or number_as_written[0] in DASHES
    return _Number(number_as_written, match["signed"] or match["bracketed"], negative)


def _quote_refusal(number: _Number, quote: QuotedFigure, text: str) -> str | None:
    normalised_passage = normalise(quote.passage)
    if len(normalised_passage) < MINIMUM_PASSAGE_LENGTH:
        return "the passage is too short to verify"
    if normalised_passage not in text:
        return "the passage is not in the document"
    if quote.scale_passage is not None:
        heading = normalise(quote.scale_passage)
        if len(heading) < MINIMUM_SCALE_PASSAGE_LENGTH or heading not in text:
            return "the scale passage is not in the document"
    if number.digits not in normalised_passage:
        return f"{number.written} does not appear in the passage"
    claim = _Claim(number, quote.scale, normalised_passage, quote.scale_passage,
                   _mentioned_scales(quote, normalised_passage), _table_scales(quote, normalised_passage, text))
    return _unsupported_reason(claim, text)


def _mentioned_scales(quote: QuotedFigure, normalised_passage: str) -> tuple[str, ...]:
    if quote.unit not in PLAIN_AMOUNT_UNITS or quote.scale != "units":
        return ()
    return tuple(name for name, word in _SCALE_WORDS.items() if word.search(normalised_passage))


def _table_scales(quote: QuotedFigure, normalised_passage: str, text: str) -> tuple[str, ...]:
    is_plain_amount = quote.unit in PLAIN_AMOUNT_UNITS and quote.scale == "units"
    if not is_plain_amount or TABLE_CELL_SEPARATOR not in normalised_passage:
        return ()
    if quote.scale_passage is not None and not _names_a_scale(quote.scale_passage):
        return ()
    found = {(heading["in"] or heading["of"]).lower() for heading in _TABLE_HEADING.finditer(text)}
    return tuple(name for name in SCALES if name in found)


def _names_a_scale(text: str) -> bool:
    return any(word.search(text) for word in _SCALE_WORDS.values()) or _TABLE_HEADING.search(text) is not None


def _unsupported_reason(claim: _Claim, text: str) -> str | None:
    standalone = re.compile(rf"(?<![\d.,]){re.escape(claim.number.digits)}(?!\d)(?![.,]\d)")
    offsets = list(_positions(claim.number.digits, claim.passage))
    first_refusal = None
    for count, passage_start in enumerate(_positions(claim.passage, text)):
        if count == MAXIMUM_PASSAGE_OCCURRENCES:
            return "the passage occurs too many times to verify; quote a longer passage"
        for offset in offsets:
            match = standalone.match(text, passage_start + offset)
            if match is None:
                continue
            refusal = _occurrence_refusal(claim, match, text)
            if refusal is None:
                return None
            first_refusal = first_refusal or refusal
    return first_refusal or f"{claim.number.written} does not appear in the passage"


def _positions(needle: str, haystack: str) -> Iterator[int]:
    start = haystack.find(needle)
    while start != -1:
        yield start
        start = haystack.find(needle, start + 1)


def _occurrence_refusal(claim: _Claim, match: re.Match, text: str) -> str | None:
    sign = _written_sign(match.start(), match.end(), text)
    if sign == NEGATIVE and not claim.number.negative:
        return f"{claim.number.written} is written as a negative in the passage"
    if sign == POSITIVE and claim.number.negative:
        return f"{claim.number.written} is not written as a negative in the passage"
    return _scale_refusal(claim, match.end(), text)


def _written_sign(start: int, end: int, text: str) -> str:
    left = _skip_currency_markers(start - 1, text)
    before = text[left] if left >= 0 else ""
    if before == "(":
        return _bracketed_sign(end, text)
    if before != "" and before in DASHES and (left == 0 or not text[left - 1].isalnum()):
        return NEGATIVE
    return POSITIVE


def _skip_currency_markers(left: int, text: str) -> int:
    while left >= 0:
        if text[left] == " ":
            left -= 1
        elif text[left] in CURRENCY_SYMBOLS:
            left = _skip_currency_prefix(left - 1, text)
        else:
            return left
    return left


def _skip_currency_prefix(left: int, text: str) -> int:
    if text[left:left + 1] == " ":
        code_start = _skip_letters(left - 1, text) + 1
        if text[code_start:left] in SPACED_CURRENCY_CODES and not _is_ascii_letter(text, code_start - 1):
            return code_start - 1
    return _skip_letters(left, text)


def _skip_letters(left: int, text: str) -> int:
    for _ in range(CURRENCY_PREFIX_LETTERS):
        if not _is_ascii_letter(text, left):
            break
        left -= 1
    return left


def _is_ascii_letter(text: str, index: int) -> bool:
    return index >= 0 and text[index].isascii() and text[index].isalpha()


def _bracketed_sign(end: int, text: str) -> str:
    right = end
    percent_seen = scale_seen = False
    while True:
        while right < len(text) and text[right] == " ":
            right += 1
        if not percent_seen and text.startswith("%", right):
            percent_seen, right = True, right + 1
            continue
        token = None if scale_seen else _SCALE_IN_BRACKETS.match(text, right)
        if token is None:
            break
        scale_seen, right = True, token.end()
    if not text.startswith(")", right):
        return POSITIVE
    return EITHER if scale_seen else NEGATIVE


def _scale_refusal(claim: _Claim, end: int, text: str) -> str | None:
    token = _SCALE_AFTER_NUMBER.match(text, end)
    if token is not None:
        stated = scale_of(token["token"])
        return None if stated == claim.scale else f"the passage says {stated}, not {claim.scale}"
    if claim.scale == "units":
        if claim.mentioned_scales:
            return (f"the passage mentions {', '.join(claim.mentioned_scales)}; "
                    "record the figure with that scale, or quote a passage that does not mention one")
        if claim.table_scales:
            return (f"this document states table amounts in {', '.join(claim.table_scales)}; "
                    "record the row with that scale and quote the heading in scale_passage, or, if this row's "
                    "table is not in that scale, quote that table's own heading in scale_passage")
        return None
    word = _SCALE_WORDS[claim.scale]
    if word.search(claim.passage) or (claim.scale_passage is not None and word.search(claim.scale_passage)):
        return None
    return f"the text does not say {claim.scale}; quote the heading that does in scale_passage"
