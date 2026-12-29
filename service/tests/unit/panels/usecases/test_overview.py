from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from solidus.kernel.facade import MetricValue, Split
from support.panel_figures import annual, data_of, panel, quarterly, series, store


def test_conversion_reconciles_a_quarterly_loss(storage):
    store(storage, *(quarterly(key, {(2025, 1): value}) for key, value in
                     [("revenue", 100), ("gross_profit", 40), ("operating_income", -5),
                      ("pretax_income", -8), ("net_income", -7)]))
    performance = panel("bar", series(), key="revenue_and_margins")

    steps = data_of(storage, performance, period_type="Q")["conversion"]

    assert [step["amount"] for step in steps] == [100, -60, 40, -45, -5, -3, 1, -7]
    assert [step["end"] for step in steps if step["subtotal"]] == [100, 40, -5, -7]


def test_valuation_uses_only_recent_closes_on_or_before_year_end(storage):
    store(storage, annual("cash", {2024: 10, 2025: 20}), annual("shares_outstanding", {2024: 2, 2025: 3}),
          annual("net_income", {2025: -2}), annual("revenue", {2025: 50}),
          metrics=[MetricValue("total_debt", "FY", 2025, None, 10, ())])
    balance = panel("bar", series("cash"), key="cash_and_long_term_debt")
    assert data_of(storage, balance)["valuations"] == []
    with closing(storage.open()) as writer:
        writer.set_price_history("MINI", "example", {
            "days": ["2024-12-20", "2025-12-30", "2026-01-02"], "close": [20, 50, 90]})

    valuation, = data_of(storage, balance)["valuations"]

    assert valuation["year"] == 2025
    assert valuation["market_cap"] == 150
    assert valuation["pe"] is None
    assert valuation["ps"] == 3
    assert [step["amount"] for step in valuation["capital"]] == [150, 10, -20, 140]

    with closing(storage.open()) as writer:
        writer.replace_splits("MINI", [Split(date(2026, 3, 10), 2)])
    assert data_of(storage, balance)["valuations"] == []


@pytest.mark.parametrize("factor, expected", [(2, []), (6, [3000])])
def test_annual_shares_must_reflect_every_split_after_the_cover_date(storage, factor, expected):
    shares, = annual("shares_outstanding", {2023: 100 * factor})
    restated = replace(shares, detail=f"as of 2024-01-15; restated for a {factor}-for-1 split")
    store(storage, annual("cash", {2023: 10}), [restated])
    with closing(storage.open()) as writer:
        writer.set_price_history("MINI", "example", {"days": ["2023-12-29"], "close": [5]})
        writer.replace_splits("MINI", [Split(date(2024, 1, 5), 4), Split(date(2024, 6, 1), 2),
                                       Split(date(2026, 3, 10), 3)])

    answer = data_of(storage, panel("bar", series("cash"), key="cash_and_long_term_debt"))

    assert [row["market_cap"] for row in answer["valuations"]] == expected
