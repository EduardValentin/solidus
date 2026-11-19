import json
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Protocol, TypeVar

import pandas as pd
import requests
import yfinance as yf

from research_data.domain.records import PriceQuote, Split

T = TypeVar("T")

CHART_API_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
CHART_TIMEOUT_SECONDS = 30
RECENT_RANGE = "1mo"
RETRY_DELAYS_SECONDS = (2, 4, 8)
THROTTLE_MARKERS = ("429", "too many requests", "expecting value")
YFINANCE = "yfinance"
CHART_API = "yahoo chart api"


class PriceSource(Protocol):
    def latest_close(self, ticker: str) -> PriceQuote: ...
    def splits(self, ticker: str) -> list[Split]: ...


class PriceUnavailable(RuntimeError):
    def __init__(self, ticker: str, reason: str) -> None:
        super().__init__(f"price data for {ticker} is unavailable: {reason}")
        self.ticker = ticker
        self.reason = reason


class _NoData(RuntimeError):
    pass


class _ChartApiError(RuntimeError):
    pass


_CHART_FAILURES = (
    requests.RequestException, _ChartApiError, KeyError, IndexError, TypeError, ValueError, ZeroDivisionError)


def _is_throttle(error: Exception) -> bool:
    message = str(error).lower()
    return isinstance(error, json.JSONDecodeError) or any(marker in message for marker in THROTTLE_MARKERS)


def _has_close(history: pd.DataFrame) -> bool:
    return not history.empty and "Close" in history and bool(history["Close"].notna().any())


def _accept_anything(value: object) -> bool:
    return True


class YahooPriceSource:
    def __init__(self, sleep: Callable[[float], None] = time.sleep) -> None:
        self._sleep = sleep

    def latest_close(self, ticker: str) -> PriceQuote:
        try:
            history = self._with_retries(
                lambda: yf.Ticker(ticker).history(period=RECENT_RANGE, auto_adjust=False),
                f"history for {ticker}", accept=_has_close)
        except _NoData as yf_error:
            try:
                return _latest_chart_close(_chart(ticker, {"range": RECENT_RANGE, "interval": "1d"}))
            except _CHART_FAILURES as error:
                raise PriceUnavailable(ticker, f"{yf_error}; chart API fallback failed: {error}") from error
        closes = history["Close"].dropna()
        return PriceQuote(closes.index[-1].date(), float(closes.iloc[-1]), YFINANCE)

    def splits(self, ticker: str) -> list[Split]:
        try:
            series = self._with_retries(lambda: yf.Ticker(ticker).splits, f"splits for {ticker}")
        except _NoData as yf_error:
            try:
                return _chart_splits(_chart(ticker, {"range": "max", "interval": "1mo", "events": "splits"}))
            except _CHART_FAILURES as error:
                raise PriceUnavailable(ticker, f"{yf_error}; chart API fallback failed: {error}") from error
        return [Split(day.date(), float(ratio)) for day, ratio in series.items()]

    def _with_retries(self, fetch: Callable[[], T], what: str, accept: Callable[[T], bool] = _accept_anything) -> T:
        attempts = len(RETRY_DELAYS_SECONDS) + 1
        throttle_error: Exception | None = None
        for delay in (*RETRY_DELAYS_SECONDS, None):
            try:
                result = fetch()
            except Exception as error:
                if not _is_throttle(error):
                    raise
                throttle_error = error
            else:
                if accept(result):
                    return result
            if delay is not None:
                self._sleep(delay)
        if throttle_error is not None:
            raise _NoData(f"yfinance throttled {what} after {attempts} attempts: {throttle_error}")
        raise _NoData(f"yfinance returned empty {what} after {attempts} attempts")


def _chart(ticker: str, query: dict[str, str]) -> dict:
    response = requests.get(CHART_API_URL.format(ticker=ticker), params=query,
                            headers={"User-Agent": BROWSER_USER_AGENT}, timeout=CHART_TIMEOUT_SECONDS)
    response.raise_for_status()
    results = (response.json().get("chart") or {}).get("result") or []
    if not results:
        raise _ChartApiError(f"chart API returned no result for {ticker}")
    return results[0]


def _trading_day(result: dict, timestamp: int) -> date:
    offset = (result.get("meta") or {}).get("gmtoffset", 0)
    return datetime.fromtimestamp(timestamp + offset, UTC).date()


def _latest_chart_close(result: dict) -> PriceQuote:
    closes = [
        (timestamp, close)
        for timestamp, close in zip(result.get("timestamp") or [], result["indicators"]["quote"][0]["close"])
        if close is not None
    ]
    if not closes:
        raise _ChartApiError("chart API returned no close")
    timestamp, close = closes[-1]
    return PriceQuote(_trading_day(result, timestamp), float(close), CHART_API)


def _chart_splits(result: dict) -> list[Split]:
    events = sorted(((result.get("events") or {}).get("splits") or {}).values(), key=lambda event: event["date"])
    return [
        Split(_trading_day(result, event["date"]), float(event["numerator"]) / float(event["denominator"]))
        for event in events
    ]
