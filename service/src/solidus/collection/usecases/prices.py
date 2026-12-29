import math
from bisect import bisect_right
from calendar import monthrange
from contextlib import closing
from datetime import date, timedelta

from solidus.kernel.facade import InvalidTicker, PriceQuote, ticker_symbol
from solidus.collection.ports.facade import DatabaseBusy, PriceUnavailable
from solidus.collection.usecases.context import ServiceContext


def collect_price(context: ServiceContext, *, ticker: str) -> dict:
    try:
        ticker = ticker_symbol(ticker)
    except InvalidTicker as error:
        return _failed(str(error))
    try:
        closes = context.prices.daily_closes(ticker)
        if not closes:
            raise PriceUnavailable(ticker, "no closing prices")
        for quote in closes:
            if not math.isfinite(quote.close) or quote.close <= 0:
                raise PriceUnavailable(ticker, f"the close {quote.close} is not a positive number")
        history = _history(closes)
        quote = closes[-1]
        splits = context.prices.splits(ticker)
    except PriceUnavailable as error:
        return _failed(str(error))
    except Exception as error:
        context.diagnostics.exception("collecting the price of %s failed", ticker)
        return _failed(f"internal error: {type(error).__name__}: {error}")
    try:
        with closing(context.store()) as store, store.transaction():
            store.lock_company(ticker)
            store.set_price(ticker, quote.as_of, quote.close, quote.source)
            store.set_price_history(ticker, quote.source, history)
            if splits:
                store.replace_splits(ticker, splits)
    except DatabaseBusy as error:
        return _failed(str(error))
    return {"status": "complete", "as_of": quote.as_of.isoformat(), "source": quote.source}


def _failed(reason: str) -> dict:
    return {"status": "failed", "reason": reason}


def _history(quotes: list[PriceQuote]) -> dict:
    closes = [quote.close for quote in quotes]
    latest = quotes[-1]
    year = [q.close for q in quotes if q.as_of > latest.as_of - timedelta(weeks=52)]
    performance = _performance(quotes)
    return {
        "performance": performance,
        "days": [q.as_of.isoformat() for q in quotes],
        "close": closes,
        "change_pct": performance["1d"]["change_pct"] if len(closes) > 1 else None,
        "low": min(year),
        "high": max(year),
        "averages": {
            str(size): [math.fsum(closes[end-size:end]) / size if end >= size else None
                        for end in range(1, len(closes) + 1)]
            for size in (20, 50, 200)
        },
    }


def _performance(quotes: list[PriceQuote]) -> dict:
    last = quotes[-1]
    days = [quote.as_of for quote in quotes]

    def through(day: date) -> int:
        return bisect_right(days, day) - 1

    def months_ago(months: int) -> int:
        year, month = divmod(last.as_of.year * 12 + last.as_of.month - 1 - months, 12)
        day = min(last.as_of.day, monthrange(year, month + 1)[1])
        return through(date(year, month + 1, day))

    starts = {
        "1d": len(days) - 2, "5d": len(days) - 6,
        "1m": months_ago(1), "3m": months_ago(3), "6m": months_ago(6),
        "ytd": through(date(last.as_of.year - 1, 12, 31)),
        "1y": months_ago(12), "5y": months_ago(60), "10y": months_ago(120), "all": 0,
    }
    return {
        key: {"start": start, "change_pct": (last.close / quotes[start].close - 1) * 100}
        for key, start in starts.items() if 0 <= start < len(days) - 1
    }
