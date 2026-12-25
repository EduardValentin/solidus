from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryStorage
from solidus.companies.ports.facade import NotFound
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import (
    Company,
    FigureAddress,
    Filing,
    LineItemValue,
    ProjectionNode,
    Split,
    TextFigure,
)
from solidus.projections.usecases.base_year import (
    base_values,
    choose_base_year,
    price_problems,
    read_company,
    split_problems,
    tracked_series,
)

MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
LOADED_AT = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
YEAR_END = date(2026, 12, 31)
SPLIT_REFUSAL = ("MINI's share count for FY2026 is from before the share split of 2027-06-01; "
                 "collect again after the next quarterly filing")
NO_PRICE = "MINI has no closing price; collect it with collect_price"


def annual(line_item, value, fiscal_year=2026, detail=""):
    status = "unmapped" if value is None else "resolved"
    return LineItemValue(line_item, "FY", fiscal_year, None, date(fiscal_year, 12, 31), value, status, None, detail)


ANNUAL_VALUES = (
    annual("revenue", 800.0, 2024), annual("revenue", 900.0, 2025), annual("revenue", 1000.0),
    annual("net_income", 150.0), annual("diluted_shares", 100.0),
)


def collected(*values, price=50.0, splits=(), filed=date(2027, 2, 10)):
    storage = InMemoryStorage()
    store = storage.open()
    store.upsert_company(MINI, LOADED_AT)
    store.mark_loaded("MINI", LOADED_AT)
    store.replace_values("MINI", values or ANNUAL_VALUES)
    store.replace_filings("MINI", [Filing("0000000002-27-000001", "10-K", filed, YEAR_END, "mini.htm", "")])
    store.replace_splits("MINI", splits)
    if price is not None:
        store.set_price("MINI", date(2026, 12, 18), price, "test")
    return storage


def tracked(name, source="line_item", period_type="FY", **fields):
    address = FigureAddress("MINI", source, fields.pop("reported_name", name), period_type)
    return ProjectionNode(name, name, "USD", reported=address, **fields)


def base_of(storage, *nodes, fiscal_year=2026):
    series = tracked_series(FigureService(storage, store_figure_sources), nodes)
    return base_values(nodes, series, fiscal_year)


def test_the_base_year_comes_from_the_reported_figures():
    storage = collected()
    storage.open().add_text_figure("MINI", TextFigure(
        "stores", "FY2026", 12.0, "count", "MINI/web/results.md", "12 stores", None, None, None))
    nodes = (tracked("revenue", base_value=1.0), tracked("stores", "text_figure"))

    assert base_of(storage, *nodes) == {"revenue": 1000.0, "stores": 12.0}
    assert base_of(storage, *nodes, fiscal_year=2025) == {"revenue": 900.0}


def test_a_node_without_a_reported_figure_uses_its_base_value():
    storage = collected(annual("revenue", 1000.0), annual("net_income", None))
    nodes = (
        ProjectionNode("exit_multiple", "Multiple", "ratio", base_value=20.0),
        ProjectionNode("free_cash_flow", "Free cash flow", "USD"),
        tracked("net_income", base_value=140.0),
        tracked("quarterly", period_type="Q", reported_name="revenue", base_value=7.0),
    )

    assert base_of(storage, *nodes) == {"exit_multiple": 20.0, "net_income": 140.0, "quarterly": 7.0}


def test_a_quarterly_figure_is_no_base_value():
    quarter = LineItemValue("revenue", "Q", 2026, 4, YEAR_END, 300.0, "resolved", None, "")

    assert base_of(collected(quarter), tracked("revenue", period_type="Q", base_value=1000.0)) == {"revenue": 1000.0}


@pytest.mark.parametrize(("given", "stored", "expected"), [
    (None, None, (2026, [])),
    (None, 2025, (2025, [])),
    (None, 2019, (2019, [])),
    (2024, 2025, (2024, [])),
    (2030, None, (2030, ["MINI has no annual revenue for FY2030; use a fiscal year from FY2024 to FY2026"])),
])
def test_the_base_year_is_the_given_the_stored_or_the_latest_with_revenue(given, stored, expected):
    values = (*ANNUAL_VALUES, annual("revenue", None, 2027))

    assert choose_base_year(read_company(collected(*values), "MINI"), given, stored) == expected


def test_a_company_without_annual_revenue_has_no_base_year():
    company = read_company(collected(annual("net_income", 150.0)), "MINI")

    assert choose_base_year(company, None, None) == (
        None, ["MINI has no annual revenue; collect it with collect_company"])


def split_refusal(storage, fiscal_year=2026):
    return split_problems(read_company(storage, "MINI"), fiscal_year)


def test_a_share_count_from_before_a_split_is_refused():
    later = [Split(date(2027, 6, 1), 2.0), Split(date(2027, 9, 1), 3.0)]
    restated = annual("diluted_shares", 200.0, detail="restated for a 2-for-1 split")

    assert split_refusal(collected(splits=later)) == [SPLIT_REFUSAL]
    assert split_refusal(collected(splits=[Split(date(2027, 2, 10), 2.0)])) == []
    assert split_refusal(collected(annual("revenue", 1000.0), restated, splits=later)) == []
    assert split_refusal(collected(splits=later), 2025) == []


def test_a_company_without_a_price_is_refused():
    assert price_problems(read_company(collected(price=None), "MINI")) == [NO_PRICE]
    assert price_problems(read_company(collected(), "MINI")) == []


def test_a_company_that_is_not_loaded_is_refused():
    storage = InMemoryStorage()
    with pytest.raises(NotFound, match="^MINI is not loaded$"):
        read_company(storage, "MINI")

    storage.open().register_company(MINI)
    with pytest.raises(NotFound, match="^MINI is not loaded$"):
        read_company(storage, "MINI")
