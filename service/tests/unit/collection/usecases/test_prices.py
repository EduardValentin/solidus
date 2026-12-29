from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from fakes import FakePriceSource
from solidus.kernel.records import Split
from solidus.collection.ports.sources import PriceUnavailable
from solidus.collection.usecases.prices import collect_price


class UnavailablePriceSource(FakePriceSource):
    def latest_close(self, ticker):
        raise PriceUnavailable(ticker, "throttled")


class BrokenSplitsSource(FakePriceSource):
    def splits(self, ticker):
        raise ValueError("bad payload")


def _with_fake_prices(context):
    return replace(context, prices=FakePriceSource(
        close=142.25, splits=(Split(date(2012, 12, 26), 2.0), Split(date(2007, 4, 3), 2.0))))


@pytest.fixture
def context_with_fake_prices(context_mini):
    return _with_fake_prices(context_mini)



def stored(context, table):
    with closing(context.read_store()) as store:
        return store.rows(table, "NKE")


def test_price_receipt_has_a_date_and_no_price(context_with_fake_prices):
    assert collect_price(context_with_fake_prices, ticker="NKE") == {
        "status": "complete", "as_of": "2026-11-18", "source": "fake"}


def test_the_price_and_splits_are_stored(context_with_fake_prices):
    collect_price(context_with_fake_prices, ticker="nke")
    assert stored(context_with_fake_prices, "price") == [
        {"ticker": "NKE", "as_of": "2026-11-18", "close": 142.25, "source": "fake"}]
    assert stored(context_with_fake_prices, "splits") == [
        {"ticker": "NKE", "date": "2007-04-03", "ratio": 2.0}, {"ticker": "NKE", "date": "2012-12-26", "ratio": 2.0}]


def test_an_invalid_symbol_fails_without_writing(context_with_fake_prices):
    assert collect_price(context_with_fake_prices, ticker="N K E") == {
        "status": "failed", "reason": "N K E is not a valid ticker symbol"}
    assert stored(context_with_fake_prices, "price") == []


def test_an_unavailable_price_fails_without_writing(context_mini):
    context = replace(context_mini, prices=UnavailablePriceSource())
    assert collect_price(context, ticker="NKE") == {
        "status": "failed", "reason": "price data for NKE is unavailable: throttled"}
    assert stored(context, "price") == []


def test_any_other_price_source_error_fails_without_writing(context_mini):
    context = replace(context_mini, prices=BrokenSplitsSource())
    assert collect_price(context, ticker="NKE") == {
        "status": "failed", "reason": "internal error: ValueError: bad payload"}
    assert stored(context, "price") == []


@pytest.mark.parametrize("close", [0.0, -1.0, float("nan"), float("inf")])
def test_a_close_that_is_not_a_positive_number_fails_without_writing(context_mini, close):
    context = replace(context_mini, prices=FakePriceSource(close=close))
    assert collect_price(context, ticker="NKE") == {
        "status": "failed", "reason": f"price data for NKE is unavailable: the close {close} is not a positive number"}
    assert stored(context, "price") == []


def test_an_empty_split_history_keeps_the_stored_splits(context_with_fake_prices):
    collect_price(context_with_fake_prices, ticker="NKE")
    context = replace(context_with_fake_prices, prices=FakePriceSource(close=150.0))
    assert collect_price(context, ticker="NKE")["status"] == "complete"
    assert len(stored(context, "splits")) == 2
    assert stored(context, "price")[0]["close"] == 150.0


def test_daily_history_has_only_trailing_observations(context_mini):
    from datetime import timedelta
    from solidus.kernel.records import PriceQuote

    class DailyPrices(FakePriceSource):
        def daily_closes(self, ticker):
            return [PriceQuote(date(2025, 1, 1) + timedelta(days=i), i + 1, "fake") for i in range(365)]

    context = replace(context_mini, prices=DailyPrices())
    collect_price(context, ticker="NKE")

    history = stored(context, "price_history")[0]["history"]
    assert history["days"][0] == "2025-01-01"
    assert (history["low"], history["high"]) == (2, 365)
    assert history["averages"]["20"][:21] == [None] * 19 + [10.5, 11.5]
    assert history["change_pct"] == pytest.approx(100 / 364)


def test_price_returns_use_sessions_and_prior_closes_at_calendar_boundaries(context_mini):
    from solidus.kernel.records import PriceQuote

    class DailyPrices(FakePriceSource):
        def daily_closes(self, ticker):
            days = ["2013-01-02", "2014-03-31", "2019-03-29", "2023-03-31", "2023-12-29",
                    "2024-01-02", "2024-02-29", "2024-03-28", "2024-03-31"]
            return [PriceQuote(date.fromisoformat(day), i + 1, "fake") for i, day in enumerate(days)]

    context = replace(context_mini, prices=DailyPrices())
    collect_price(context, ticker="NKE")

    returns = stored(context, "price_history")[0]["history"]["performance"]
    assert {key: value["start"] for key, value in returns.items()} == {
        "1d": 7, "5d": 3, "1m": 6, "3m": 4, "6m": 3, "ytd": 4, "1y": 3, "5y": 2, "10y": 1, "all": 0,
    }
    assert returns["1d"]["change_pct"] == 12.5
    assert returns["all"]["change_pct"] == 800


def test_a_single_price_has_no_returns(context_with_fake_prices):
    collect_price(context_with_fake_prices, ticker="NKE")
    assert stored(context_with_fake_prices, "price_history")[0]["history"]["performance"] == {}
