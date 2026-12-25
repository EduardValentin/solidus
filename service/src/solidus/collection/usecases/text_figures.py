import hashlib
from contextlib import closing

from solidus.kernel.facade import InvalidTicker, TextFigure, ticker_symbol
from solidus.figures.facade import figure_value, normalise, quote_refusal, QuotedFigure
from solidus.collection.ports.facade import CompanyDocumentRefused, DatabaseBusy, SCALES, UNITS
from solidus.collection.usecases.company_documents import company_document, MAXIMUM_DOCUMENT_BYTES, saved_document
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.web_documents import WEB_KIND

_TEXT_ARGUMENTS = ("ticker", "name", "period", "number_as_written", "scale", "unit", "document", "passage")


def record_text_figure(context: ServiceContext, *, ticker: str, name: str, period: str,
                       number_as_written: str, scale: str, unit: str, document: str, passage: str,
                       scale_passage: str | None = None) -> dict:
    refusal = _request_refusal(context, locals())
    if refusal is not None:
        return _refused(refusal)
    ticker = ticker_symbol(ticker)
    try:
        source = company_document(context, ticker, document, maximum_bytes=MAXIMUM_DOCUMENT_BYTES)
    except (CompanyDocumentRefused, DatabaseBusy) as error:
        return _refused(str(error))
    quote = QuotedFigure(number_as_written, scale, unit, passage, scale_passage)
    refusal = quote_refusal(quote, source.text)
    if refusal is not None:
        return _refused(refusal)
    value = figure_value(quote)
    try:
        with closing(context.store()) as store, store.transaction():
            store.lock_company(ticker)
            saved = saved_document(store, source.path)
            store.add_text_figure(ticker, TextFigure(
                name, period, value, unit, source.path,
                passage=None if saved is None or saved.kind == WEB_KIND else passage,
                passage_sha256=hashlib.sha256(normalise(passage).encode("utf-8")).hexdigest(),
                source_url=None if saved is None else saved.url,
                saved_at=None if saved is None or saved.saved_at is None else saved.saved_at.isoformat()))
    except DatabaseBusy as error:
        return _refused(str(error))
    return {"stored": True, "reason": None, "value": value}


def _refused(reason: str) -> dict:
    return {"stored": False, "reason": reason, "value": None}


def _request_refusal(context: ServiceContext, arguments: dict) -> str | None:
    reason = _check_text(arguments)
    if reason is not None:
        return reason
    try:
        ticker = ticker_symbol(arguments["ticker"])
        reason = _check_kind(arguments["scale"], arguments["unit"], arguments["name"], arguments["period"])
        if reason is None and not context.has_collected(ticker):
            reason = f"{ticker} has not been collected"
    except (InvalidTicker, DatabaseBusy) as refusal:
        return str(refusal)
    return reason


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
