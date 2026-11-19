import re
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from research_data.domain.records import TextFigure
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.context import ServiceContext

SCALES = {"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
UNITS = ("USD", "USD per share", "percent", "count")
MINIMUM_PASSAGE_LENGTH = 20
_MAGNITUDE = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_NUMBER = re.compile(rf"[-−]?(?P<signed>{_MAGNITUDE})|\((?P<bracketed>{_MAGNITUDE})\)")


class _Refused(Exception):
    pass


def record_text_figure(context: ServiceContext, *, subject: str, ticker: str, name: str, period: str,
                       number_as_written: str, scale: str, unit: str, document: str, passage: str) -> dict:
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
        _check_kind(scale, unit, name, period)
        text = _read_raw_document(context, subject, document)
        number = _parse_number(number_as_written)
        _check_quote(number_as_written, passage, text)
    except (InvalidTicker, _Refused) as refusal:
        return {"stored": False, "reason": str(refusal), "value": None}
    value = float(number * SCALES[scale])
    with closing(context.store(subject)) as store:
        store.add_text_figure(ticker, TextFigure(name, period, value, unit, document, passage))
    return {"stored": True, "reason": None, "value": value}


def _check_kind(scale: str, unit: str, name: str, period: str) -> None:
    if scale not in SCALES:
        raise _Refused(f"scale must be one of {', '.join(SCALES)}")
    if unit not in UNITS:
        raise _Refused(f"unit must be one of {', '.join(UNITS)}")
    if not name.strip() or not period.strip():
        raise _Refused("name and period are required")


def _read_raw_document(context: ServiceContext, subject: str, document: str) -> str:
    try:
        raw_folder = (context.workspace / "tickers" / subject / ".raw").resolve()
        path = (context.workspace / document).resolve()
    except (OSError, ValueError):
        raise _Refused("the document is not under the raw folder") from None
    if Path(document).is_absolute() or not path.is_relative_to(raw_folder):
        raise _Refused("the document is not under the raw folder")
    try:
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        pass
    raise _Refused("the document does not exist")


def _parse_number(number_as_written: str) -> Decimal:
    match = _NUMBER.fullmatch(number_as_written)
    if match is None:
        raise _Refused(f"{number_as_written} is not a number")
    magnitude = Decimal((match["signed"] or match["bracketed"]).replace(",", ""))
    negative = match["bracketed"] is not None or number_as_written[0] in "-−"
    return -magnitude if negative else magnitude


def _check_quote(number_as_written: str, passage: str, text: str) -> None:
    quoted = _normalise(passage)
    if len(quoted) < MINIMUM_PASSAGE_LENGTH:
        raise _Refused("the passage is too short to verify")
    if quoted not in _normalise(text):
        raise _Refused("the passage is not in the document")
    whole_number = re.compile(rf"(?<!\d)(?<!\d[.,]){re.escape(number_as_written)}(?!\d)(?![.,]\d)")
    if whole_number.search(quoted) is None:
        raise _Refused(f"{number_as_written} does not appear in the passage")


def _normalise(text: str) -> str:
    return " ".join(text.split())
