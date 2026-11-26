from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from database_states import free_pages, leave_free_pages
from fakes import FakePriceSource
from research_data.domain.records import Split
from research_data.fetch.price_source import PriceUnavailable
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.prices import collect_price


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


@pytest.fixture
def sqlite_context_with_fake_prices(sqlite_context_mini):
    return _with_fake_prices(sqlite_context_mini)


def stored(context, table):
    with closing(context.store("NKE")) as store:
        return store.rows(table, "NKE")


def test_price_receipt_has_a_date_and_no_price(context_with_fake_prices):
    assert collect_price(context_with_fake_prices, subject="NKE", ticker="NKE") == {
        "status": "complete", "as_of": "2026-11-18", "source": "fake"}


def test_the_price_and_splits_are_stored(sqlite_context_with_fake_prices):
    collect_price(sqlite_context_with_fake_prices, subject="nke", ticker="nke")
    assert stored(sqlite_context_with_fake_prices, "price") == [
        {"ticker": "NKE", "as_of": "2026-11-18", "close": 142.25, "source": "fake"}]
    assert stored(sqlite_context_with_fake_prices, "splits") == [
        {"ticker": "NKE", "date": "2007-04-03", "ratio": 2.0}, {"ticker": "NKE", "date": "2012-12-26", "ratio": 2.0}]


def test_an_invalid_symbol_fails_without_writing(sqlite_context_with_fake_prices):
    assert collect_price(sqlite_context_with_fake_prices, subject="NKE", ticker="N K E") == {
        "status": "failed", "reason": "N K E is not a valid ticker symbol"}
    assert not sqlite_context_with_fake_prices.database_path("NKE").exists()


def test_an_unavailable_price_fails_without_writing(sqlite_context_mini):
    context = replace(sqlite_context_mini, prices=UnavailablePriceSource())
    assert collect_price(context, subject="NKE", ticker="NKE") == {
        "status": "failed", "reason": "price data for NKE is unavailable: throttled"}
    assert not context.database_path("NKE").exists()


def test_any_other_price_source_error_fails_without_writing(sqlite_context_mini):
    context = replace(sqlite_context_mini, prices=BrokenSplitsSource())
    assert collect_price(context, subject="NKE", ticker="NKE") == {
        "status": "failed", "reason": "internal error: ValueError: bad payload"}
    assert not context.database_path("NKE").exists()


@pytest.mark.parametrize("close", [0.0, -1.0, float("nan"), float("inf")])
def test_a_close_that_is_not_a_positive_number_fails_without_writing(sqlite_context_mini, close):
    context = replace(sqlite_context_mini, prices=FakePriceSource(close=close))
    assert collect_price(context, subject="NKE", ticker="NKE") == {
        "status": "failed", "reason": f"price data for NKE is unavailable: the close {close} is not a positive number"}
    assert not context.database_path("NKE").exists()


def test_an_empty_split_history_keeps_the_stored_splits(sqlite_context_with_fake_prices):
    collect_price(sqlite_context_with_fake_prices, subject="NKE", ticker="NKE")
    context = replace(sqlite_context_with_fake_prices, prices=FakePriceSource(close=150.0))
    assert collect_price(context, subject="NKE", ticker="NKE")["status"] == "complete"
    assert len(stored(context, "splits")) == 2
    assert stored(context, "price")[0]["close"] == 150.0


def test_the_file_is_compact_after_the_write(sqlite_context_with_fake_prices):
    path = sqlite_context_with_fake_prices.database_path("NKE")
    SqliteStore(path).close()
    leave_free_pages(path)
    assert collect_price(sqlite_context_with_fake_prices, subject="NKE", ticker="NKE")["status"] == "complete"
    assert free_pages(path) == 0
