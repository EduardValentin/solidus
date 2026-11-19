import re
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from research_data.domain.records import TextFigure
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.context import ServiceContext

SCALES = {"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
UNITS = ("USD", "USD per share", "percent", "count")
MINIMUM_PASSAGE_LENGTH = 20
MINIMUM_SCALE_PASSAGE_LENGTH = 10
MAXIMUM_DOCUMENT_BYTES = 50 * 1024 * 1024
MAXIMUM_PASSAGE_OCCURRENCES = 1_000
TABLE_CELL_SEPARATOR = " | "
CURRENCY_SYMBOLS = "$€£"
DASHES = "-−–"
_MAGNITUDE = r"(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
_NUMBER = re.compile(rf"[-−]?(?P<signed>{_MAGNITUDE})|\((?P<bracketed>{_MAGNITUDE})\)")
_SCALE_WORDS = {
    "thousands": re.compile(r"\bthousands?\b", re.IGNORECASE),
    "millions": re.compile(r"\bmillions?\b", re.IGNORECASE),
    "billions": re.compile(r"\bbillions?\b", re.IGNORECASE),
}
_SCALE_TOKENS = {
    "thousand": "thousands", "thousands": "thousands", "k": "thousands",
    "million": "millions", "millions": "millions", "m": "millions", "mm": "millions", "mn": "millions",
    "mln": "millions",
    "billion": "billions", "billions": "billions", "b": "billions", "bn": "billions", "bln": "billions",
}
_SCALE_AFTER_NUMBER = re.compile(
    rf"[ -]?(?P<token>{'|'.join(sorted(_SCALE_TOKENS, key=len, reverse=True))})(?![^\W_])", re.IGNORECASE)
_TABLE_HEADING = re.compile(r"\bin (thousands|millions|billions)\b", re.IGNORECASE)
_TEXT_ARGUMENTS = ("subject", "ticker", "name", "period", "number_as_written", "scale", "unit", "document", "passage")


class _Refused(Exception):
    pass


@dataclass(frozen=True)
class _Number:
    written: str
    digits: str
    negative: bool

    @property
    def value(self) -> Decimal:
        magnitude = Decimal(self.digits.replace(",", ""))
        return -magnitude if self.negative else magnitude


@dataclass(frozen=True)
class _Claim:
    number: _Number
    scale: str
    passage: str
    scale_passage: str | None
    table_scales: tuple[str, ...]


def record_text_figure(context: ServiceContext, *, subject: str, ticker: str, name: str, period: str,
                       number_as_written: str, scale: str, unit: str, document: str, passage: str,
                       scale_passage: str | None = None) -> dict:
    arguments = locals()
    try:
        _check_text(arguments)
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
        _check_kind(scale, unit, name, period)
        stored_path, text = _read_raw_document(context, subject, document)
        number = _parse_number(number_as_written)
        _check_quote(number, scale, unit, passage, scale_passage, _normalise(text))
    except (InvalidTicker, _Refused) as refusal:
        return {"stored": False, "reason": str(refusal), "value": None}
    value = float(number.value * SCALES[scale])
    with closing(context.store(subject)) as store:
        store.add_text_figure(ticker, TextFigure(name, period, value, unit, stored_path, passage))
    return {"stored": True, "reason": None, "value": value}


def _check_text(arguments: dict) -> None:
    for name in _TEXT_ARGUMENTS:
        if not isinstance(arguments[name], str):
            raise _Refused(f"{name} must be text")
    if arguments["scale_passage"] is not None and not isinstance(arguments["scale_passage"], str):
        raise _Refused("scale_passage must be text")


def _check_kind(scale: str, unit: str, name: str, period: str) -> None:
    if scale not in SCALES:
        raise _Refused(f"scale must be one of {', '.join(SCALES)}")
    if unit not in UNITS:
        raise _Refused(f"unit must be one of {', '.join(UNITS)}")
    if not name.strip() or not period.strip():
        raise _Refused("name and period are required")


def _read_raw_document(context: ServiceContext, subject: str, document: str) -> tuple[str, str]:
    raw_root = context.workspace / "tickers" / subject / ".raw"
    try:
        raw_folder = raw_root.resolve()
        path = (context.workspace / document).resolve()
    except (OSError, ValueError):
        raise _Refused("the document is not under the raw folder") from None
    if Path(document).is_absolute() or not path.is_relative_to(raw_folder):
        raise _Refused("the document is not under the raw folder")
    try:
        if path.is_file():
            if path.stat().st_size > MAXIMUM_DOCUMENT_BYTES:
                raise _Refused("the document is too large to verify")
            text = path.read_text(encoding="utf-8", errors="replace")
            stored_path = (raw_root / path.relative_to(raw_folder)).relative_to(context.workspace).as_posix()
            return stored_path, text
    except OSError:
        pass
    raise _Refused("the document does not exist")


def _parse_number(number_as_written: str) -> _Number:
    match = _NUMBER.fullmatch(number_as_written)
    if match is None:
        raise _Refused(f"{number_as_written} is not a number")
    negative = match["bracketed"] is not None or number_as_written[0] in DASHES
    return _Number(number_as_written, match["signed"] or match["bracketed"], negative)


def _check_quote(number: _Number, scale: str, unit: str, passage: str, scale_passage: str | None,
                 text: str) -> None:
    quoted = _normalise(passage)
    if len(quoted) < MINIMUM_PASSAGE_LENGTH:
        raise _Refused("the passage is too short to verify")
    if quoted not in text:
        raise _Refused("the passage is not in the document")
    if scale_passage is not None:
        heading = _normalise(scale_passage)
        if len(heading) < MINIMUM_SCALE_PASSAGE_LENGTH or heading not in text:
            raise _Refused("the scale passage is not in the document")
    claim = _Claim(number, scale, quoted, scale_passage, _table_scales(unit, scale, quoted, text))
    _find_supporting_occurrence(claim, text)


def _table_scales(unit: str, scale: str, quoted: str, text: str) -> tuple[str, ...]:
    if unit != "USD" or scale != "units" or TABLE_CELL_SEPARATOR not in quoted:
        return ()
    found = {heading.lower() for heading in _TABLE_HEADING.findall(text)}
    return tuple(name for name in SCALES if name in found)


def _find_supporting_occurrence(claim: _Claim, text: str) -> None:
    standalone = re.compile(rf"(?<![\d.,]){re.escape(claim.number.digits)}(?!\d)(?![.,]\d)")
    offsets = list(_positions(claim.number.digits, claim.passage))
    first_refusal = None
    for count, passage_start in enumerate(_positions(claim.passage, text)):
        if count == MAXIMUM_PASSAGE_OCCURRENCES:
            raise _Refused("the passage occurs too many times to verify; quote a longer passage")
        for offset in offsets:
            match = standalone.match(text, passage_start + offset)
            if match is None:
                continue
            refusal = _occurrence_refusal(claim, match, text)
            if refusal is None:
                return
            first_refusal = first_refusal or refusal
    raise _Refused(first_refusal or f"{claim.number.written} does not appear in the passage")


def _positions(needle: str, haystack: str) -> Iterator[int]:
    start = haystack.find(needle)
    while start != -1:
        yield start
        start = haystack.find(needle, start + 1)


def _occurrence_refusal(claim: _Claim, match: re.Match, text: str) -> str | None:
    written_negative = _written_as_negative(match.start(), match.end(), text)
    if written_negative and not claim.number.negative:
        return f"{claim.number.written} is written as a negative in the passage"
    if claim.number.negative and not written_negative:
        return f"{claim.number.written} is not written as a negative in the passage"
    return _scale_refusal(claim, match.end(), text)


def _written_as_negative(start: int, end: int, text: str) -> bool:
    left = start - 1
    while left >= 0 and (text[left] == " " or text[left] in CURRENCY_SYMBOLS):
        left -= 1
    before = text[left] if left >= 0 else ""
    if before == "(":
        return _closing_bracket_follows(end, text)
    if before != "" and before in DASHES:
        return left == 0 or not text[left - 1].isalnum()
    return False


def _closing_bracket_follows(end: int, text: str) -> bool:
    right = end
    while right < len(text) and text[right] == " ":
        right += 1
    if right < len(text) and text[right] == "%":
        right += 1
    while right < len(text) and text[right] == " ":
        right += 1
    return right < len(text) and text[right] == ")"


def _scale_refusal(claim: _Claim, end: int, text: str) -> str | None:
    token = _SCALE_AFTER_NUMBER.match(text, end)
    if token is not None:
        stated = _SCALE_TOKENS[token["token"].lower()]
        return None if stated == claim.scale else f"the passage says {stated}, not {claim.scale}"
    if claim.scale == "units":
        if claim.table_scales:
            return (f"this document states table amounts in {', '.join(claim.table_scales)}; "
                    "record the row with that scale and quote the heading in scale_passage")
        return None
    word = _SCALE_WORDS[claim.scale]
    if word.search(claim.passage) or (claim.scale_passage is not None and word.search(claim.scale_passage)):
        return None
    return f"the text does not say {claim.scale}; quote the heading that does in scale_passage"


def _normalise(text: str) -> str:
    return " ".join(text.split())
