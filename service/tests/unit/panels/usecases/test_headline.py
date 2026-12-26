from datetime import date

import pytest

from solidus.kernel.facade import LineItemValue, MetricValue
from support.panel_figures import annual, data_of, formula, members, panel, quarterly, series, store

BY_SEGMENT = {"key": "segments", "figure": {"source": "breakdown", "name": "segments/*"}}


def metric(name: str, values: dict[int, float]) -> list[MetricValue]:
    return [MetricValue(name, "FY", year, None, value, ()) for year, value in values.items()]


def table(columns: list[str], *rows: tuple[str, list[float | None]], unit: str = "USD") -> dict:
    return {"name": "built", "title": "Built", "notes": [], "columns": ["", *columns], "rows": [
        {"figure": None, "cells": [{"text": label, "value": None, "unit": None}, *(
            {"text": str(value), "value": value, "unit": None if value is None else unit} for value in values)]}
        for label, values in rows]}


def headline_of_table(storage, built: dict) -> dict | None:
    return data_of(storage, panel("built_table", table="returns"), table_data=lambda company, spec: built)["headline"]


@pytest.fixture
def with_two_items(storage):
    store(storage, annual("revenue", {2025: 100.0, 2026: 110.0}), annual("capex", {2025: 10.0, 2026: 5.0}))
    return storage


@pytest.mark.parametrize("panel_type", ["line", "table", "bar"])
def test_the_first_series_leads(with_two_items, panel_type):
    headline = data_of(with_two_items, panel(panel_type, series("capex"), series()))["headline"]

    assert headline == {"label": "Capital expenditures", "unit": "USD", "period": "FY2026", "value": 5.0, "last_known": None,
                        "previous_period": "FY2025", "previous": 10.0, "change_pct": -50.0, "history": [10.0, 5.0]}


def test_the_series_of_a_figure_leads(with_two_items):
    assert data_of(with_two_items, panel("figure", series(label="Sales")))["headline"]["label"] == "Sales"


def test_the_first_bar_leads_bars_and_lines(with_two_items):
    payload = panel("bar_line", formula("capex / revenue * 100", "capex", "revenue", axis="line"),
                    series(axis="bar"), series("capex", axis="bar"))

    assert data_of(with_two_items, payload)["headline"]["label"] == "Revenue"


def test_the_actual_series_leads_an_assumption(with_two_items):
    payload = panel("assumption_actual", series("capex", role="assumed"), series(role="actual"))

    assert data_of(with_two_items, payload)["headline"]["label"] == "Revenue"


def test_the_share_of_the_largest_member_leads_a_breakdown(storage):
    store(storage, breakdowns=members(
        "segments", {"Europe": {2025: 60.0, 2026: 40.0}, "North America": {2025: 40.0, 2026: 80.0}},
        shares={"Europe": {2025: 60.0, 2026: 33.0}, "North America": {2025: 40.0, 2026: 67.0}}))

    headline = data_of(storage, panel("bar", BY_SEGMENT), table_data=lambda company, spec: table([]))["headline"]

    assert headline == {"label": "North America, share of revenue in FY2026", "unit": "percent", "period": "FY2026", "value": 67.0, "last_known": None,
                        "previous_period": "FY2025", "previous": 40.0, "change_pct": None, "history": [40.0, 67.0]}


def test_the_first_row_with_a_value_leads_a_built_table(storage):
    built = table(["FY2025", "FY2026"], ("Assets", [None, None]), ("Cash", [20.0, 30.0]), ("Debt", [1.0, 2.0]))

    assert headline_of_table(storage, built) == {
        "label": "Cash", "unit": "USD", "period": "FY2026", "value": 30.0, "last_known": None,
        "previous_period": "FY2025", "previous": 20.0, "change_pct": 50.0, "history": [20.0, 30.0]}


@pytest.mark.parametrize(("latest", "earlier", "period", "previous_period"), [
    ("FY2026 Q3, ended 28 Feb 2026", "FY2025 Q3, ended 28 Feb 2025", "FY2026 Q3", "FY2025 Q3"),
    ("Year ended 31 May 2026", "Year ended 31 May 2025", "Year ended 31 May 2026", "Year ended 31 May 2025"),
    ("3 Jan 2026", "28 Dec 2024", "3 Jan 2026", "28 Dec 2024"),
    ("28 Dec 2024", "30 Dec 2023", "28 Dec 2024", "30 Dec 2023"),
    ("Year ended 1 Jan 2022", "Year ended 2 Jan 2021", "Year ended 1 Jan 2022", "Year ended 2 Jan 2021"),
])
def test_a_table_with_the_latest_period_first_is_read_by_period(storage, latest, earlier, period, previous_period):
    headline = headline_of_table(storage, table([latest, earlier], ("Revenue", [120.0, 100.0])))

    assert (headline["period"], headline["value"]) == (period, 120.0)
    assert (headline["previous_period"], headline["previous"]) == (previous_period, 100.0)
    assert (headline["change_pct"], headline["history"]) == (20.0, [100.0, 120.0])


def test_a_quarter_in_a_table_is_compared_with_the_same_quarter_a_year_earlier(storage):
    quarters = ["FY2025 Q3", "FY2025 Q4", "FY2026 Q1", "FY2026 Q2", "FY2026 Q3", "FY2026 Q4"]

    headline = headline_of_table(storage, table(quarters, ("Revenue", [1.0, 2.0, 3.0, 4.0, 5.0, 6.0])))

    assert (headline["previous_period"], headline["change_pct"]) == ("FY2025 Q4", 200.0)
    assert headline["history"] == [2.0, 3.0, 4.0, 5.0, 6.0]


@pytest.mark.parametrize("columns", [
    ["3 years to FY2026", "FY2017 to FY2026"],
    ["NKE, year ended 31 May 2026 (fiscal 2026)", "FY2026"],
    ["Date", "Name"],
    ["Year ended 31 Dec 2025", "Year ended 31 May 2025"],
])
def test_a_table_not_over_one_fiscal_period_a_column_has_no_headline(storage, columns):
    assert headline_of_table(storage, table(columns, ("Revenue", [1.0, 2.0]))) is None


def test_the_indent_of_a_row_is_no_part_of_the_label(storage):
    assert headline_of_table(storage, table(["FY2026"], ("\xa0\xa0Net income", [1.0])))["label"] == "Net income"


def test_a_table_with_no_period_or_no_value_has_no_headline(storage):
    assert headline_of_table(storage, table([], ("Revenue", []))) is None
    assert headline_of_table(storage, table(["FY2026"], ("Revenue", [None]))) is None


def test_the_first_series_with_a_value_leads(with_two_items):
    headline = data_of(with_two_items, panel("line", series("inventory"), series()))["headline"]

    assert (headline["label"], headline["value"]) == ("Revenue", 110.0)


def test_no_series_with_a_value_leaves_no_headline(with_two_items):
    assert data_of(with_two_items, panel("line", series("inventory")))["headline"] is None


def test_a_balance_without_quarters_gives_way_to_the_next_bar_against_the_quarter_before(storage):
    store(storage, annual("long_term_debt", {2026: 9.0}), quarterly("cash", {(2026, 1): 2.0, (2026, 2): 3.0}))
    payload = panel("bar_line", series("long_term_debt", axis="bar"), series("cash", axis="bar"),
                    formula("cash / revenue * 100", "cash", "revenue", axis="line"))

    headline = data_of(storage, payload, period_type="Q")["headline"]

    assert (headline["label"], headline["value"]) == ("Cash and cash equivalents", 3.0)
    assert (headline["previous_period"], headline["previous"]) == ("FY2026 Q1", 2.0)


def test_a_figure_with_no_value_in_the_latest_period_shows_the_last_one_known(storage):
    store(storage, annual("revenue", {2023: 80.0, 2024: 100.0, 2025: None}))

    headline = data_of(storage, panel("figure", series()))["headline"]

    assert headline == {"label": "Revenue", "unit": "USD", "period": "FY2025", "value": None,
                        "last_known": {"period": "FY2024", "value": 100.0}, "previous_period": None,
                        "previous": None, "change_pct": None, "history": [80.0, 100.0, None]}


def test_the_latest_period_is_the_companys_even_where_the_figure_stops_earlier(storage):
    store(storage, annual("revenue", {2023: 80.0, 2024: 100.0}), annual("capex", {2024: 1.0, 2025: 2.0}))

    headline = data_of(storage, panel("figure", series()))["headline"]

    assert (headline["period"], headline["value"], headline["history"]) == ("FY2025", None, [80.0, 100.0, None])
    assert headline["last_known"] == {"period": "FY2024", "value": 100.0}


def test_a_quarterly_headline_is_the_companys_latest_quarter(storage):
    store(storage, quarterly("revenue", {(2026, 1): 80.0, (2026, 2): None}))

    headline = data_of(storage, panel("figure", series()), period_type="Q")["headline"]

    assert (headline["period"], headline["value"]) == ("FY2026 Q2", None)
    assert headline["last_known"] == {"period": "FY2026 Q1", "value": 80.0}


def test_a_figure_never_known_still_names_the_period_without_it(storage):
    store(storage, annual("revenue", {2026: None}))

    headline = data_of(storage, panel("figure", series()))["headline"]

    assert (headline["period"], headline["value"], headline["last_known"]) == ("FY2026", None, None)


def test_a_breakdown_that_stops_early_has_no_current_share(storage):
    store(storage, annual("revenue", {2024: 100.0, 2025: 110.0}), breakdowns=members(
        "segments", {"Europe": {2024: 100.0}}, shares={"Europe": {2024: 100.0}}))

    headline = data_of(storage, panel("bar", BY_SEGMENT), table_data=lambda company, spec: table([]))["headline"]

    assert (headline["period"], headline["value"]) == ("FY2025", None)
    assert headline["label"] == "Europe, share of revenue"
    assert headline["last_known"] == {"period": "FY2024", "value": 100.0}


def test_a_built_table_that_stops_before_the_companys_latest_year_has_no_current_value(storage):
    store(storage, annual("revenue", {2025: 100.0, 2026: 110.0}))

    headline = headline_of_table(storage, table(["FY2024", "FY2025"], ("Members", [20.0, 30.0])))

    assert (headline["period"], headline["value"]) == ("FY2026", None)
    assert headline["last_known"] == {"period": "FY2025", "value": 30.0}


@pytest.mark.parametrize(("value", "previous"), [(-64.0, 15.0), (0.0, 15.0), (15.0, -64.0), (-32.0, -64.0)])
def test_a_change_across_or_below_zero_has_no_percentage(storage, value, previous):
    store(storage, annual("revenue", {2025: previous, 2026: value}))

    headline = data_of(storage, panel("figure", series()))["headline"]

    assert (headline["previous"], headline["change_pct"]) == (previous, None)


@pytest.mark.parametrize(("source", "name", "previous_period", "previous"), [
    ("line_item", "revenue", "FY2025 Q2", 1.0),
    ("line_item", "cash", "FY2026 Q1", 2.0),
])
def test_a_quarterly_flow_is_compared_a_year_back_and_a_balance_one_quarter_back(
        storage, source, name, previous_period, previous):
    store(storage, quarterly(name, {(2025, 2): 1.0, (2026, 1): 2.0, (2026, 2): 3.0}))

    headline = data_of(storage, panel("figure", series(name, source=source)), period_type="Q")["headline"]

    assert (headline["previous_period"], headline["previous"]) == (previous_period, previous)


def test_the_first_quarter_of_a_balance_is_compared_with_the_year_before_it(storage):
    store(storage, quarterly("cash", {(2025, 4): 1.0, (2026, 1): 2.0}))

    headline = data_of(storage, panel("figure", series("cash")), period_type="Q")["headline"]

    assert headline["previous_period"] == "FY2025 Q4"


@pytest.mark.parametrize("earlier", [{}, {2025: None}, {2024: 90.0}])
def test_a_value_with_none_a_year_earlier_has_no_change(storage, earlier):
    store(storage, annual("revenue", earlier | {2026: 100.0}))

    headline = data_of(storage, panel("figure", series()))["headline"]

    assert (headline["previous_period"], headline["previous"], headline["change_pct"]) == (None, None, None)


@pytest.mark.parametrize("earlier", [0.0, -10.0])
def test_a_change_from_zero_or_less_has_no_percentage(storage, earlier):
    store(storage, annual("revenue", {2025: earlier, 2026: 100.0}))

    headline = data_of(storage, panel("figure", series()))["headline"]

    assert (headline["previous_period"], headline["previous"], headline["change_pct"]) == ("FY2025", earlier, None)


def test_a_percentage_has_an_earlier_value_and_no_change_in_percent(storage):
    store(storage, metrics=metric("roic_pct", {2025: 20.0, 2026: 30.0}))

    headline = data_of(storage, panel("figure", series("roic_pct", "metric")))["headline"]

    assert (headline["unit"], headline["value"], headline["previous"]) == ("percent", 30.0, 20.0)
    assert headline["change_pct"] is None


def test_a_change_too_large_to_be_a_number_is_left_out(storage):
    store(storage, annual("revenue", {2025: 1e-300, 2026: 1e15}))

    assert data_of(storage, panel("figure", series()))["headline"]["change_pct"] is None


def test_the_headline_is_read_after_the_transform(storage):
    store(storage, annual("revenue", {2024: 100.0, 2025: 110.0, 2026: 132.0}))

    headline = data_of(storage, panel("line", series(transform="yoy_growth")))["headline"]

    assert (headline["unit"], headline["value"], headline["previous"]) == ("percent", 20.0, 10.0)
    assert headline["history"] == [None, 10.0, 20.0]


def test_the_number_of_periods_asked_for_does_not_change_the_headline(storage):
    store(storage, annual("revenue", {year: float(year) for year in range(2019, 2027)}))

    one, every = (data_of(storage, panel("line", series()), limit=limit) for limit in (1, 40))

    assert len(one["periods"]) == 1
    assert one["headline"] == every["headline"]
    assert one["headline"]["history"] == [2022.0, 2023.0, 2024.0, 2025.0, 2026.0]


def test_quarters_are_compared_with_the_same_quarter_a_year_earlier(storage):
    store(storage, quarterly("revenue", {(2025, 1): 50.0, (2025, 4): 90.0, (2026, 1): 60.0}))

    headline = data_of(storage, panel("figure", series()), period_type="Q")["headline"]

    assert (headline["period"], headline["previous_period"], headline["change_pct"]) == ("FY2026 Q1", "FY2025 Q1", 20.0)
    assert headline["history"] == [50.0, 90.0, 60.0]


@pytest.mark.parametrize("name", ["revenue", "inventory"])
def test_the_first_year_after_a_change_of_year_end_is_compared_with_nothing(storage, name):
    store(storage, [LineItemValue(name, "FY", end.year, None, end, value, "resolved", None, "")
                    for end, value in ((date(2021, 12, 31), 100.0), (date(2023, 3, 31), 120.0))])

    headline = data_of(storage, panel("line", series(name)))["headline"]

    assert (headline["value"], headline["previous"], headline["previous_period"]) == (120.0, None, None)


def test_a_balance_is_not_compared_across_the_transition_period(storage):
    store(storage, [LineItemValue("inventory", "Q", year, quarter, end, value, "resolved", None, "")
                    for year, quarter, end, value in ((2022, 4, date(2021, 12, 31), 90.0),
                                                      (2023, 1, date(2022, 6, 30), 95.0))])

    headline = data_of(storage, panel("line", series("inventory")), period_type="Q")["headline"]

    assert (headline["value"], headline["previous"]) == (95.0, None)


def quarters_ended(storage, *ends: tuple[int, int, date]):
    store(storage, [LineItemValue("revenue", "Q", year, quarter, end, 1.0, "resolved", None, "")
                    for year, quarter, end in ends])


def test_a_table_of_quarters_is_compared_by_date_and_not_by_name(storage):
    quarters_ended(storage, (2019, 4, date(2019, 6, 28)), (2020, 4, date(2021, 1, 1)))

    found = headline_of_table(storage, table(["FY2019 Q4", "FY2020 Q4"], ("Revenue", [100.0, 250.0])))

    assert (found["period"], found["value"], found["previous"], found["change_pct"]) == ("FY2020 Q4", 250.0, None, None)


def test_a_table_of_quarters_finds_the_one_a_year_earlier_under_another_number(storage):
    quarters_ended(storage, (2021, 2, date(2021, 6, 30)), (2023, 1, date(2022, 6, 30)))

    found = headline_of_table(storage, table(["FY2021 Q2", "FY2023 Q1"], ("Revenue", [100.0, 110.0])))

    assert (found["previous_period"], found["change_pct"]) == ("FY2021 Q2", pytest.approx(10.0))


def test_a_column_left_empty_keeps_the_headline_of_the_quarter(storage):
    built = table(["FY2020 Q3, ended 2 Oct 2020", "A year earlier"], ("Revenue", [100.0, None]))

    found = headline_of_table(storage, built)

    assert (found["period"], found["value"], found["previous"]) == ("FY2020 Q3", 100.0, None)
