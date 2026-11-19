import re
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
MINUS_SIGNS = "-−"
_MAGNITUDE = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_NUMBER = re.compile(rf"[-−]?(?P<signed>{_MAGNITUDE})|\((?P<bracketed>{_MAGNITUDE})\)")
_SCALE_WORDS = {
    "thousands": re.compile(r"\bthousands?\b", re.IGNORECASE),
    "millions": re.compile(r"\bmillions?\b", re.IGNORECASE),
    "billions": re.compile(r"\bbillions?\b", re.IGNORECASE),
}
_SCALE_AFTER_NUMBER = {
    "thousands": re.compile(r" ?(?:thousands?|K)(?![^\W_])", re.IGNORECASE),
    "millions": re.compile(r" ?(?:millions?|MM|M)(?![^\W_])", re.IGNORECASE),
    "billions": re.compile(r" ?(?:billions?|BN|B)(?![^\W_])", re.IGNORECASE),
}
_TEXT_ARGUMENTS = ("subject", "ticker", "name", "period", "number_as_written", "scale", "unit", "document", "passage")


class _Refused(Exception):
    pass


@dataclass(frozen=True)
class _Occurrence:
    start: int
    end: int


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
        _check_quote(number_as_written, scale, passage, scale_passage, _normalise(text))
    except (InvalidTicker, _Refused) as refusal:
        return {"stored": False, "reason": str(refusal), "value": None}
    value = float(number * SCALES[scale])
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


def _parse_number(number_as_written: str) -> Decimal:
    match = _NUMBER.fullmatch(number_as_written)
    if match is None:
        raise _Refused(f"{number_as_written} is not a number")
    magnitude = Decimal((match["signed"] or match["bracketed"]).replace(",", ""))
    negative = match["bracketed"] is not None or number_as_written[0] in MINUS_SIGNS
    return -magnitude if negative else magnitude


def _check_quote(number_as_written: str, scale: str, passage: str, scale_passage: str | None, text: str) -> None:
    quoted = _normalise(passage)
    if len(quoted) < MINIMUM_PASSAGE_LENGTH:
        raise _Refused("the passage is too short to verify")
    if quoted not in text:
        raise _Refused("the passage is not in the document")
    occurrences = _standalone_occurrences(number_as_written, quoted, text)
    if not occurrences:
        raise _Refused(f"{number_as_written} does not appear in the passage")
    if number_as_written[0].isdigit():
        occurrences = [o for o in occurrences if not _written_as_negative(o, text)]
        if not occurrences:
            raise _Refused(f"{number_as_written} is written as a negative in the passage")
    _check_scale(scale, quoted, scale_passage, occurrences, text)


def _standalone_occurrences(number_as_written: str, quoted: str, text: str) -> list[_Occurrence]:
    standalone = re.compile(rf"(?<!\d)(?<!\d[.,]){re.escape(number_as_written)}(?!\d)(?![.,]\d)")
    found = []
    for passage_start in _positions(quoted, text):
        for offset in _positions(number_as_written, quoted):
            match = standalone.match(text, passage_start + offset)
            if match is not None:
                found.append(_Occurrence(match.start(), match.end()))
    return found


def _positions(needle: str, haystack: str) -> list[int]:
    positions = []
    start = haystack.find(needle)
    while start != -1:
        positions.append(start)
        start = haystack.find(needle, start + 1)
    return positions


def _written_as_negative(occurrence: _Occurrence, text: str) -> bool:
    before = text[occurrence.start - 1] if occurrence.start > 0 else ""
    after = text[occurrence.end] if occurrence.end < len(text) else ""
    if before == "(" and after == ")":
        return True
    follows_digit = occurrence.start > 1 and text[occurrence.start - 2].isdigit()
    return before != "" and before in MINUS_SIGNS and not follows_digit


def _check_scale(scale: str, quoted: str, scale_passage: str | None, occurrences: list[_Occurrence],
                 text: str) -> None:
    if scale_passage is not None:
        heading = _normalise(scale_passage)
        if len(heading) < MINIMUM_SCALE_PASSAGE_LENGTH or heading not in text:
            raise _Refused("the scale passage is not in the document")
    if scale == "units":
        stated = [_scale_after(o, text) for o in occurrences]
        if None not in stated:
            raise _Refused(f"the passage says {stated[0]}, not units")
        return
    shown = (
        _SCALE_WORDS[scale].search(quoted) is not None
        or any(_SCALE_AFTER_NUMBER[scale].match(text, o.end) for o in occurrences)
        or (scale_passage is not None and _SCALE_WORDS[scale].search(scale_passage) is not None)
    )
    if not shown:
        raise _Refused(f"the text does not say {scale}; quote the heading that does in scale_passage")


def _scale_after(occurrence: _Occurrence, text: str) -> str | None:
    return next((scale for scale, token in _SCALE_AFTER_NUMBER.items() if token.match(text, occurrence.end)), None)


def _normalise(text: str) -> str:
    return " ".join(text.split())
