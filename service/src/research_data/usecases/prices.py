import logging
import math
from contextlib import closing

from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.fetch.price_source import PriceUnavailable
from research_data.store.sqlite_store import DatabaseBusy, SchemaMismatch
from research_data.usecases.context import ServiceContext

logger = logging.getLogger(__name__)


def collect_price(context: ServiceContext, *, subject: str, ticker: str) -> dict:
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    except InvalidTicker as error:
        return _failed(str(error))
    try:
        quote = context.prices.latest_close(ticker)
        if not math.isfinite(quote.close) or quote.close <= 0:
            raise PriceUnavailable(ticker, f"the close {quote.close} is not a positive number")
        splits = context.prices.splits(ticker)
    except PriceUnavailable as error:
        return _failed(str(error))
    except Exception as error:
        logger.exception("collecting the price of %s failed", ticker)
        return _failed(f"internal error: {type(error).__name__}: {error}")
    try:
        with closing(context.store(subject)) as store:
            with store.transaction():
                store.set_price(ticker, quote.as_of, quote.close, quote.source)
                if splits:
                    store.replace_splits(ticker, splits)
            store.compact()
    except (SchemaMismatch, DatabaseBusy) as error:
        return _failed(str(error))
    return {"status": "complete", "as_of": quote.as_of.isoformat(), "source": quote.source}


def _failed(reason: str) -> dict:
    return {"status": "failed", "reason": reason}
