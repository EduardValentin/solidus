import hashlib
from contextlib import closing
from dataclasses import dataclass
from pathlib import PurePosixPath

from research_data.domain.numbers import SCALES
from research_data.domain.records import SavedDocument, TextFigure
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.errors import DatabaseBusy, SchemaMismatch
from research_data.usecases.ports import StoreReader
from research_data.usecases.context import ServiceContext
from research_data.usecases.quoted_figures import QuotedFigure, figure_value, normalise, quote_refusal
from research_data.usecases.web_documents import WEB_KIND

UNITS = ("USD", "USD per share", "percent", "count")
MAXIMUM_DOCUMENT_BYTES = 50 * 1024 * 1024
_TEXT_ARGUMENTS = ("subject", "ticker", "name", "period", "number_as_written", "scale", "unit", "document", "passage")


@dataclass(frozen=True)
class _RawDocument:
    path: str
    text: str


def record_text_figure(context: ServiceContext, *, subject: str, ticker: str, name: str, period: str,
                       number_as_written: str, scale: str, unit: str, document: str, passage: str,
                       scale_passage: str | None = None) -> dict:
    refusal = _request_refusal(context, locals())
    if refusal is not None:
        return _refused(refusal)
    subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    raw = _raw_document_or_refusal(context, subject, document)
    if isinstance(raw, str):
        return _refused(raw)
    quote = QuotedFigure(number_as_written, scale, unit, passage, scale_passage)
    refusal = quote_refusal(quote, raw.text)
    if refusal is not None:
        return _refused(refusal)
    value = figure_value(quote)
    try:
        with closing(context.store(subject)) as store:
            saved = _saved_document(store, raw.path)
            store.add_text_figure(ticker, TextFigure(
                name, period, value, unit, raw.path,
                passage=None if saved is None or saved.kind == WEB_KIND else passage,
                passage_sha256=hashlib.sha256(normalise(passage).encode("utf-8")).hexdigest(),
                source_url=None if saved is None else saved.url,
                saved_at=None if saved is None or saved.saved_at is None else saved.saved_at.isoformat()))
    except (SchemaMismatch, DatabaseBusy) as error:
        return _refused(str(error))
    return {"stored": True, "reason": None, "value": value}


def _refused(reason: str) -> dict:
    return {"stored": False, "reason": reason, "value": None}


def _request_refusal(context: ServiceContext, arguments: dict) -> str | None:
    reason = _check_text(arguments)
    if reason is not None:
        return reason
    try:
        subject = ticker_symbol(arguments["subject"])
        ticker_symbol(arguments["ticker"])
        reason = _check_kind(arguments["scale"], arguments["unit"], arguments["name"], arguments["period"])
        if reason is None and not context.has_collected(subject):
            reason = f"{subject} has not been collected"
    except (InvalidTicker, SchemaMismatch, DatabaseBusy) as refusal:
        return str(refusal)
    return reason


def _saved_document(store: StoreReader, path: str) -> SavedDocument | None:
    documents = store.documents_at(path)
    return next((document for document in documents if document.kind == WEB_KIND), documents[0] if documents else None)


def _check_text(arguments: dict) -> str | None:
    for name in _TEXT_ARGUMENTS:
        if not isinstance(arguments[name], str):
            return f"{name} must be text"
    if arguments["scale_passage"] is not None and not isinstance(arguments["scale_passage"], str):
        return "scale_passage must be text"
    return None


def _check_kind(scale: str, unit: str, name: str, period: str) -> str | None:
    if scale not in SCALES:
        return f"scale must be one of {', '.join(SCALES)}"
    if unit not in UNITS:
        return f"unit must be one of {', '.join(UNITS)}"
    if not name.strip() or not period.strip():
        return "name and period are required"
    return None


def _raw_document_or_refusal(context: ServiceContext, subject: str, document: str) -> _RawDocument | str:
    raw_root = PurePosixPath("tickers", subject, ".raw")
    raw_folder = context.files.resolved(raw_root.as_posix())
    path = context.files.resolved(document)
    if (PurePosixPath(document).is_absolute() or raw_folder is None or path is None
            or not PurePosixPath(path).is_relative_to(raw_folder)):
        return "the document is not under the raw folder"
    size = context.files.size(path)
    if size is None:
        return "the document does not exist"
    if size > MAXIMUM_DOCUMENT_BYTES:
        return "the document is too large to verify"
    try:
        text = context.files.read(path).decode("utf-8", errors="replace")
    except OSError:
        return "the document does not exist"
    return _RawDocument((raw_root / PurePosixPath(path).relative_to(raw_folder)).as_posix(), text)
