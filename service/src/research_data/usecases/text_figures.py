import hashlib
import re
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
from pathlib import PurePosixPath

from research_data.domain.numbers import (
    CURRENCY_SYMBOLS, END_OF_TOKEN, MAGNITUDE, SCALE_TOKENS, SCALES, alternatives, magnitude, scale_of,
)
from research_data.domain.records import SavedDocument, TextFigure
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.ports import DatabaseBusy, SchemaMismatch
from research_data.usecases.context import ServiceContext
from research_data.usecases.web_documents import WEB_KIND

UNITS = ("USD", "USD per share", "percent", "count")
MINIMUM_PASSAGE_LENGTH = 20
MINIMUM_SCALE_PASSAGE_LENGTH = 10
MAXIMUM_DOCUMENT_BYTES = 50 * 1024 * 1024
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


def record_text_figure(context: ServiceContext, *, subject: str, ticker: str, name: str, period: str,
                       number_as_written: str, scale: str, unit: str, document: str, passage: str,
                       scale_passage: str | None = None) -> dict:
    arguments = locals()
    try:
        _check_text(arguments)
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
        _check_kind(scale, unit, name, period)
        if not context.has_collected(subject):
            raise _Refused(f"{subject} has not been collected")
        stored_path, text = _read_raw_document(context, subject, document)
        number = _parse_number(number_as_written)
        _check_quote(number, scale, unit, passage, scale_passage, _normalise(text))
    except (InvalidTicker, _Refused, SchemaMismatch, DatabaseBusy) as refusal:
        return {"stored": False, "reason": str(refusal), "value": None}
    value = float(number.value * SCALES[scale])
    try:
        with closing(context.store(subject)) as store:
            saved = _saved_document(store, stored_path)
            store.add_text_figure(ticker, TextFigure(
                name, period, value, unit, stored_path,
                passage=None if saved is None or saved.kind == WEB_KIND else passage,
                passage_sha256=hashlib.sha256(_normalise(passage).encode("utf-8")).hexdigest(),
                source_url=None if saved is None else saved.url,
                saved_at=None if saved is None or saved.saved_at is None else saved.saved_at.isoformat()))
    except (SchemaMismatch, DatabaseBusy) as error:
        return {"stored": False, "reason": str(error), "value": None}
    return {"stored": True, "reason": None, "value": value}


def _saved_document(store: SqliteStore, path: str) -> SavedDocument | None:
    documents = store.documents_at(path)
    return next((document for document in documents if document.kind == WEB_KIND), documents[0] if documents else None)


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
    raw_root = PurePosixPath("tickers", subject, ".raw")
    raw_folder = context.files.resolved(raw_root.as_posix())
    path = context.files.resolved(document)
    if (PurePosixPath(document).is_absolute() or raw_folder is None or path is None
            or not PurePosixPath(path).is_relative_to(raw_folder)):
        raise _Refused("the document is not under the raw folder")
    size = context.files.size(path)
    if size is None:
        raise _Refused("the document does not exist")
    if size > MAXIMUM_DOCUMENT_BYTES:
        raise _Refused("the document is too large to verify")
    try:
        text = context.files.read(path).decode("utf-8", errors="replace")
    except OSError:
        raise _Refused("the document does not exist") from None
    return (raw_root / PurePosixPath(path).relative_to(raw_folder)).as_posix(), text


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
    if number.digits not in quoted:
        raise _Refused(f"{number.written} does not appear in the passage")
    claim = _Claim(number, scale, quoted, scale_passage, _mentioned_scales(unit, scale, quoted),
                   _table_scales(unit, scale, quoted, scale_passage, text))
    _find_supporting_occurrence(claim, text)


def _mentioned_scales(unit: str, scale: str, quoted: str) -> tuple[str, ...]:
    if unit not in PLAIN_AMOUNT_UNITS or scale != "units":
        return ()
    return tuple(name for name, word in _SCALE_WORDS.items() if word.search(quoted))


def _table_scales(unit: str, scale: str, quoted: str, scale_passage: str | None, text: str) -> tuple[str, ...]:
    if unit not in PLAIN_AMOUNT_UNITS or scale != "units" or TABLE_CELL_SEPARATOR not in quoted:
        return ()
    if scale_passage is not None and not _names_a_scale(scale_passage):
        return ()
    found = {(heading["in"] or heading["of"]).lower() for heading in _TABLE_HEADING.finditer(text)}
    return tuple(name for name in SCALES if name in found)


def _names_a_scale(text: str) -> bool:
    return any(word.search(text) for word in _SCALE_WORDS.values()) or _TABLE_HEADING.search(text) is not None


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


def _normalise(text: str) -> str:
    return " ".join(text.split())
