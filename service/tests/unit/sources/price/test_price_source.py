from datetime import date
from unittest.mock import MagicMock, PropertyMock

import pandas as pd
import pytest
import responses
from responses import matchers

from solidus.kernel.records import PriceQuote, Split
from solidus.sources.price import source as price_source
from solidus.sources.price.source import YahooPriceSource
from solidus.collection.ports.sources import PriceUnavailable

pytestmark = pytest.mark.usefixtures("mocked_network")

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/AAPL"


def history(closes, days):
    return pd.DataFrame(
        {"Open": closes, "High": closes, "Low": closes, "Close": closes, "Volume": [1_000] * len(closes)},
        index=pd.to_datetime(days).tz_localize("America/New_York"))


def chart_payload():
    return {"chart": {"result": [{
        "meta": {"symbol": "AAPL", "gmtoffset": -18000},
        "timestamp": [1767364200, 1767450600, 1767623400],
        "events": {"splits": {
            "1767623400": {"date": 1767623400, "numerator": 4.0, "denominator": 1.0, "splitRatio": "4:1"},
            "1267623400": {"date": 1267623400, "numerator": 3.0, "denominator": 2.0, "splitRatio": "3:2"},
        }},
        "indicators": {"quote": [{
            "open": [100.0, 101.0, 26.0], "high": [102.0, 103.0, 26.5], "low": [99.0, 100.0, 25.5],
            "close": [101.5, 102.5, None], "volume": [1_000_000, 1_100_000, None],
        }]},
    }], "error": None}}


@pytest.fixture
def ticker(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(price_source.yf, "Ticker", lambda symbol: fake)
    return fake


@pytest.fixture
def prices(sleeps):
    return YahooPriceSource(sleep=sleeps.append)


def throttle(ticker):
    ticker.history.side_effect = RuntimeError("Expecting value: line 1 column 1")
    type(ticker).splits = PropertyMock(side_effect=RuntimeError("429 Too Many Requests"))


def chart_answers(query):
    responses.add(responses.GET, CHART_URL, json=chart_payload(), match=[matchers.query_param_matcher(query)])


def test_the_latest_close_comes_from_yfinance(prices, ticker, sleeps):
    ticker.history.return_value = history([101.5, 102.5, float("nan")], ["2026-11-16", "2026-11-17", "2026-11-18"])
    assert prices.latest_close("AAPL") == PriceQuote(date(2026, 11, 17), 102.5, "yfinance")
    ticker.history.assert_called_once_with(period="1mo", auto_adjust=False)
    assert sleeps == []


def test_empty_history_is_retried_then_accepted(prices, ticker, sleeps):
    ticker.history.side_effect = [pd.DataFrame(), pd.DataFrame(), history([10.0], ["2026-11-18"])]
    assert prices.latest_close("AAPL").close == 10.0
    assert sleeps == [2, 4]


def test_unrelated_errors_are_not_retried(prices, ticker, sleeps):
    ticker.history.side_effect = ValueError("invalid period")
    with pytest.raises(ValueError, match="invalid period"):
        prices.latest_close("AAPL")
    assert sleeps == []


def test_a_throttled_yfinance_falls_back_to_the_chart_api(prices, ticker, sleeps):
    throttle(ticker)
    chart_answers({"range": "1mo", "interval": "1d"})
    assert prices.latest_close("AAPL") == PriceQuote(date(2026, 1, 3), 102.5, "yahoo chart api")
    assert sleeps == [2, 4, 8]
    assert "Mozilla" in responses.calls[0].request.headers["User-Agent"]


def test_an_empty_yfinance_history_falls_back_to_the_chart_api(prices, ticker, sleeps):
    ticker.history.return_value = pd.DataFrame()
    chart_answers({"range": "1mo", "interval": "1d"})
    assert prices.latest_close("AAPL").source == "yahoo chart api"


def test_no_close_from_either_path_is_unavailable(prices, ticker):
    throttle(ticker)
    responses.add(responses.GET, CHART_URL, status=429)
    with pytest.raises(PriceUnavailable, match="AAPL.*throttled history for AAPL after 4 attempts.*chart API"):
        prices.latest_close("AAPL")


def test_a_chart_result_without_closes_is_unavailable(prices, ticker):
    throttle(ticker)
    payload = chart_payload()
    payload["chart"]["result"][0]["indicators"]["quote"][0]["close"] = [None, None, None]
    responses.add(responses.GET, CHART_URL, json=payload)
    with pytest.raises(PriceUnavailable, match="chart API returned no close"):
        prices.latest_close("AAPL")


def test_splits_come_from_yfinance(prices, ticker):
    ticker.splits = pd.Series([2.0, 4.0], index=pd.to_datetime(["2014-06-09", "2020-08-31"]).tz_localize("UTC"))
    assert prices.splits("AAPL") == [Split(date(2014, 6, 9), 2.0), Split(date(2020, 8, 31), 4.0)]


def test_no_splits_is_a_valid_answer(prices, ticker, sleeps):
    ticker.splits = pd.Series([], dtype=float)
    assert prices.splits("AAPL") == []
    assert sleeps == []


def test_throttled_splits_fall_back_to_the_chart_api(prices, ticker):
    throttle(ticker)
    chart_answers({"range": "max", "interval": "1mo", "events": "splits"})
    assert prices.splits("AAPL") == [Split(date(2010, 3, 3), 1.5), Split(date(2026, 1, 5), 4.0)]


def test_splits_from_neither_path_are_unavailable(prices, ticker):
    throttle(ticker)
    responses.add(responses.GET, CHART_URL, json={"chart": {"result": None, "error": {"code": "Not Found"}}})
    with pytest.raises(PriceUnavailable, match="chart API returned no result for AAPL"):
        prices.splits("AAPL")
