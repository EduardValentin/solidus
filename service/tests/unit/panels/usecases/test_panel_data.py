from contextlib import closing
from datetime import date

import pytest

from solidus.collection.usecases.facade import table_data_of
from solidus.kernel.facade import LineItemValue, MetricValue, TextFigure, YearEndChange
from support.panel_figures import annual, data_of, formula, members, panel, quarterly, series, store


def labels(answer: dict) -> list[str]:
    return [period["label"] for period in answer["periods"]]


def values_of(one_series: dict) -> list[float | None]:
    return [point["value"] for point in one_series["points"]]


def test_a_panel_answers_with_its_figures(storage):
    store(storage, annual("revenue", {2025: 900e6, 2026: 1_000e6}), annual("inventory", {2026: None}, "not_reported"))

    answer = data_of(storage, panel("table", series(), series("inventory", label="Stock")), title="Renamed")

    assert answer == {
        "panel_id": 7, "company": "MINI", "type": "table", "title": "Renamed", "period_type": "FY",
        "follows_period_switch": False,
        "periods": [
            {"fiscal_year": 2025, "fiscal_quarter": None, "period_end": "2025-12-31", "label": "FY2025", "after_transition": None},
            {"fiscal_year": 2026, "fiscal_quarter": None, "period_end": "2026-12-31", "label": "FY2026", "after_transition": None},
        ],
        "more_periods": 0,
        "series": [
            {"key": "revenue", "label": "Revenue", "unit": "USD", "axis": None, "role": None,
             "figure": {"source": "line_item", "name": "revenue"}, "missing": None,
             "points": [{"value": 900e6, "status": "resolved", "text": "900"},
                        {"value": 1_000e6, "status": "resolved", "text": "1,000"}]},
            {"key": "inventory", "label": "Stock", "unit": "USD", "axis": None, "role": None,
             "figure": {"source": "line_item", "name": "inventory"}, "missing": None,
             "points": [{"value": None, "status": "unmapped", "text": "—"},
                        {"value": None, "status": "not_reported", "text": "not reported"}]},
        ],
        "headline": {"label": "Revenue", "unit": "USD", "period": "FY2026", "value": 1_000e6, "last_known": None,
                     "previous_period": "FY2025", "previous": 900e6, "change_pct": pytest.approx(100 / 9),
                     "history": [900e6, 1_000e6]},
        "members": None, "table": None, "gap": None, "gap_notes": [], "unavailable": None,
    }


def test_a_series_whose_figure_is_gone_is_returned_as_missing_with_the_reason(storage):
    store(storage, annual("revenue", {2026: 1_000.0}))

    answer = data_of(storage, panel("table", series(), series("capex"), formula("revenue - capex", "revenue", "capex")))

    reason = "MINI has no annual figure for this."
    assert [each["missing"] for each in answer["series"]] == [None, reason, reason]
    assert values_of(answer["series"][0]) == [1_000.0]
    assert answer["series"][1]["points"] == [{"value": None, "status": "unmapped", "text": "—"}]
    assert answer["unavailable"] is None


def test_a_missing_series_is_named_in_words(storage):
    store(storage, annual("revenue", {2026: 1_000.0}))
    by_channel = {"key": "channels", "figure": {"source": "breakdown", "name": "channels/*"}}

    answer = data_of(storage, panel("line", series("capex"), series("roic_pct", source="metric")))
    breakdown = data_of(storage, panel("bar", by_channel))

    assert [each["label"] for each in answer["series"]] == ["Capital expenditures", "Return on invested capital"]
    assert [(each["label"], each["missing"]) for each in breakdown["series"]] == [
        ("Channels", "MINI has no revenue breakdown by sales channel.")]


def test_a_formula_is_computed_per_period(storage):
    store(storage, annual("revenue", {2024: 80.0, 2025: 100.0, 2026: 200.0}),
          annual("gross_profit", {2025: 40.0, 2026: 90.0}))
    margin = formula("gross_profit / revenue * 100", "gross_profit", "revenue")
    added = formula("revenue - prior(revenue)", "revenue", key="added", unit="USD")

    answer = data_of(storage, panel("line", margin, added), limit=2)

    assert labels(answer) == ["FY2025", "FY2026"]
    assert values_of(answer["series"][0]) == [40.0, 45.0]
    assert values_of(answer["series"][1]) == [20.0, 100.0]
    assert answer["series"][0]["points"][1] == {"value": 45.0, "status": "computed", "text": "45.0%"}
    assert answer["series"][0]["figure"] is None


def test_a_formula_is_empty_where_an_input_is_missing_or_the_result_is_no_number(storage):
    store(storage, annual("revenue", {2025: 100.0, 2026: 1e300}), annual("gross_profit", {2026: 1e300}))

    answer = data_of(storage, panel("line", formula("gross_profit * revenue", "gross_profit", "revenue")))

    assert answer["series"][0]["points"] == [{"value": None, "status": "unmapped", "text": "—"}] * 2


def test_every_member_of_a_breakdown_becomes_a_series(storage):
    store(storage, breakdowns=[
        *members("segments", {"North America": {2025: 60.0, 2026: 75.0}, "Europe": {2025: 40.0, 2026: 25.0}}),
        *members("regions", {"World": {2026: 100.0}})])
    every_member = {"key": "by_segment", "figure": {"source": "breakdown", "name": "segments/*"}}

    plain = data_of(storage, panel("line", every_member))
    shares = data_of(storage, panel("line", every_member | {"transform": "share_of_total"}))

    assert [(each["key"], each["label"], each["figure"]["name"], values_of(each)) for each in plain["series"]] == [
        ("by_segment/Europe", "Europe", "segments/Europe", [40.0, 25.0]),
        ("by_segment/North America", "North America", "segments/North America", [60.0, 75.0]),
    ]
    assert [(each["unit"], values_of(each)) for each in shares["series"]] == [
        ("percent", [40.0, 25.0]), ("percent", [60.0, 75.0])]


BY_SEGMENT = {"key": "segments", "figure": {"source": "breakdown", "name": "segments/*"}}
SEGMENT_TABLE = {"name": "revenue_by_segment", "title": "Revenue by segment", "columns": ["", "FY2026"], "rows": [],
                 "notes": []}


def test_a_breakdown_answers_its_members_and_its_table(storage):
    store(storage, breakdowns=[
        *members("segments", {"North America": {2025: 60e6, 2026: 75e6}, "Europe": {2025: 40e6, 2026: 25e6},
                              "Closed": {2025: 5e6, 2026: None}}, growth={"North America": 25.0, "Europe": -37.5}),
        *members("regions", {"World": {2026: 100e6}})])
    asked = []

    def table_data(company: str, spec: str) -> dict:
        asked.append((company, spec))
        return SEGMENT_TABLE

    answer = data_of(storage, panel("bar", BY_SEGMENT, stacked=True), table_data=table_data)

    assert answer["members"] == [
        {"label": "North America", "text": "75", "growth_pct": 25.0, "share_pct": None, "compared_with": "FY2025"},
        {"label": "Europe", "text": "25", "growth_pct": -37.5, "share_pct": None, "compared_with": "FY2025"},
        {"label": "Closed", "text": "—", "growth_pct": None, "share_pct": None, "compared_with": None},
    ]
    assert (answer["table"], asked) == (SEGMENT_TABLE, [("MINI", "revenue_by_segment")])
    assert len(answer["series"]) == 3


def test_the_members_are_of_the_latest_year_with_an_amount(storage):
    store(storage, breakdowns=members("segments", {"Europe": {2024: 30e6, 2025: 40e6, 2026: None}}))

    answer = data_of(storage, panel("bar", BY_SEGMENT), table_data=lambda company, spec: SEGMENT_TABLE)

    assert answer["members"] == [{"label": "Europe", "text": "40", "growth_pct": None, "share_pct": None, "compared_with": None}]


def test_a_company_without_the_breakdown_has_no_members_and_no_table(storage):
    answer = data_of(storage, panel("bar", BY_SEGMENT))

    assert (answer["headline"], answer["members"], answer["table"]) == (None, None, None)
    assert answer["unavailable"] == "not available for this company"


def test_a_breakdown_keeps_its_chart_when_its_table_cannot_be_built(storage):
    store(storage, breakdowns=members("segments", {"Europe": {2026: 40e6}}))

    def refuse(company: str, spec: str) -> dict:
        raise ValueError("no breakdown named segments is stored")

    answer = data_of(storage, panel("bar", BY_SEGMENT), table_data=refuse)

    assert (answer["table"], answer["unavailable"]) == (None, None)
    assert len(answer["series"]) == len(answer["members"]) == 1


def test_a_pinned_series_ignores_the_period_asked_for(storage):
    store(storage, annual("revenue", {2025: 100.0}), quarterly("revenue", {(2025, 1): 20.0, (2025, 2): 30.0}))

    pinned = data_of(storage, panel("line", series(period_type="Q")), period_type="FY")
    free = data_of(storage, panel("line", series()), period_type="Q")

    assert labels(pinned) == labels(free) == ["FY2025 Q1", "FY2025 Q2"]
    assert (pinned["follows_period_switch"], free["follows_period_switch"]) == (False, True)


def test_a_year_comes_after_its_quarters(storage):
    store(storage, annual("revenue", {2024: 90.0, 2025: 100.0}), quarterly("revenue", {(2025, 4): 30.0, (2026, 1): 31.0}))

    answer = data_of(storage, panel("line", series(period_type="Q"), series(key="annual")))

    assert labels(answer) == ["FY2024", "FY2025 Q4", "FY2025", "FY2026 Q1"]


def test_the_latest_periods_are_returned_and_the_rest_counted(storage):
    store(storage, annual("revenue", {2023: 50.0, 2024: 100.0, 2025: 110.0, 2026: 220.0}))
    growth = series(key="growth", transform="yoy_growth")
    index = series(key="index", transform="index_100")

    answer = data_of(storage, panel("line", growth, index), limit=2)

    assert labels(answer) == ["FY2025", "FY2026"]
    assert answer["more_periods"] == 2
    assert [(each["unit"], values_of(each)) for each in answer["series"]] == [
        ("percent", [10.0, 100.0]), ("index", [100.0, 200.0])]


@pytest.mark.parametrize(("limit", "returned"), [(0, 1), (-5, 1), (1_000, 200)])
def test_the_number_of_periods_is_bounded(storage, limit, returned):
    store(storage, annual("revenue", {year: 1.0 for year in range(1700, 1950)}))

    answer = data_of(storage, panel("line", series()), limit=limit)

    assert (len(answer["periods"]), answer["more_periods"]) == (returned, 250 - returned)


def test_growth_skips_no_year(storage):
    store(storage, annual("revenue", {2023: 50.0, 2025: 110.0}))

    answer = data_of(storage, panel("line", series(transform="yoy_growth")))

    assert values_of(answer["series"][0]) == [None, None]


def test_a_missing_series_empties_the_shares_of_the_others(storage):
    store(storage, annual("revenue", {2026: 100.0}))
    of_total = {"transform": "share_of_total"}

    answer = data_of(storage, panel("bar", series(**of_total), series("capex", **of_total)))

    assert values_of(answer["series"][0]) == [None]


def test_a_text_figure_keeps_its_own_unit_and_has_no_period_end(storage):
    with closing(storage.open()) as writer:
        writer.add_text_figure("MINI", TextFigure("stores", "FY2026", 1_050.0, "stores", "MINI/a.md", None, "0" * 64))

    answer = data_of(storage, panel("figure", series("stores", "text_figure")))

    assert answer["periods"][0]["period_end"] is None
    assert answer["series"][0]["points"][0]["text"] == "1,050"


def test_a_panel_with_no_series_left_is_not_available_for_this_company(storage):
    answer = data_of(storage, panel("line", series(), series("roic_pct", "metric")))

    assert answer["unavailable"] == "not available for this company"
    assert (answer["periods"], answer["headline"], answer["members"]) == ([], None, None)
    assert [each["points"] for each in answer["series"]] == [[], []]


def test_a_broken_panel_answers_with_its_reason(storage):
    answer = data_of(storage, panel("pie", series()))

    assert answer["unavailable"].startswith("pie is not a panel type; use one of ")
    assert (answer["type"], answer["series"], answer["table"]) == ("pie", [], None)
    assert (answer["headline"], answer["members"]) == (None, None)


def test_an_unknown_period_type_is_refused(storage):
    with pytest.raises(ValueError, match="^period_type must be one of FY, Q, TTM$"):
        data_of(storage, panel("line", series()), period_type="M")


def test_a_built_table_panel_returns_the_catalogue_table(storage, collected_mini):
    answer = data_of(storage, panel("built_table", table="income_statement"),
                     table_data=lambda company, spec: table_data_of(collected_mini, company, spec))

    assert answer["table"] == table_data_of(collected_mini, "MINI", "income_statement")
    assert (answer["series"], answer["periods"], answer["follows_period_switch"]) == ([], [], False)
    assert answer["unavailable"] is None


def test_a_table_that_cannot_be_built_says_why(storage):
    def refuse(company: str, spec: str) -> dict:
        raise ValueError("no breakdown named segments is stored")

    answer = data_of(storage, panel("built_table", table="revenue_by_segment"), table_data=refuse)

    assert (answer["table"], answer["unavailable"]) == (None, "no breakdown named segments is stored")
    assert (answer["headline"], answer["members"]) == (None, None)


def test_the_latest_quarter_is_resolved_when_data_is_asked_for(storage):
    latest = panel("built_table", table="quarter_results", argument="latest")
    named = panel("built_table", table="quarter_results", argument="FY2025Q1")
    asked = []

    def table_data(company: str, spec: str) -> dict:
        asked.append((company, spec))
        return {"name": "quarter_results", "columns": [""], "rows": []}

    assert data_of(storage, latest, table_data=table_data)["unavailable"] == "MINI has no stored quarter"
    store(storage, annual("revenue", {2027: 1.0}), quarterly("revenue", {(2025, 4): 1.0, (2026, 1): 1.0}))
    data_of(storage, latest, table_data=table_data)
    store(storage, quarterly("revenue", {(2026, 1): 1.0}), metrics=[MetricValue("eps", "Q", 2026, 2, 1.0, ())])
    data_of(storage, latest, table_data=table_data)
    data_of(storage, named, table_data=table_data)

    assert asked == [("MINI", "quarter_results FY2026Q1"), ("MINI", "quarter_results FY2026Q2"),
                     ("MINI", "quarter_results FY2025Q1")]


@pytest.fixture
def moved(storage):
    ends = {2020: date(2020, 12, 31), 2021: date(2021, 12, 31), 2023: date(2023, 3, 31), 2024: date(2024, 3, 31)}
    store(storage, [LineItemValue("revenue", "FY", year, None, end, value, "resolved", None, "")
                    for (year, end), value in zip(ends.items(), (100.0, 110.0, 120.0, 150.0))])
    change = YearEndChange(2021, date(2021, 12, 31), 2023, date(2022, 4, 1), date(2023, 3, 31))
    with closing(storage.open()) as writer:
        writer.replace_year_end_changes("MINI", [change])
    return storage


def test_the_first_year_after_a_change_of_year_end_names_the_transition_before_it(moved):
    storage = moved

    answer = data_of(storage, panel("line", series()))

    assert [period["after_transition"] for period in answer["periods"]] == [None, None, "1 Jan 2022 to 31 Mar 2022", None]
    assert answer["gap"] == "The year end moved: 1 Jan 2022 to 31 Mar 2022 is in neither FY2021 nor FY2023."


def test_a_chart_of_only_the_years_after_a_change_says_nothing_of_it(moved):
    storage = moved

    answer = data_of(storage, panel("line", series()), limit=1)

    assert ([period["after_transition"] for period in answer["periods"]], answer["gap"]) == ([None], None)


def test_no_growth_is_given_across_a_change_of_year_end(moved):
    storage = moved
    prior = formula("(revenue / prior(revenue) - 1) * 100", "revenue")

    answer = data_of(storage, panel("line", series(transform="yoy_growth"), prior))

    for each in answer["series"]:
        assert values_of(each) == [None, pytest.approx(10.0), None, pytest.approx(25.0)]


def test_a_change_that_leaves_no_transition_still_gives_the_reason_for_the_missing_growth(storage):
    ends = {2021: date(2021, 12, 31), 2022: date(2022, 12, 17)}
    store(storage, [LineItemValue("revenue", "FY", year, None, end, 100.0, "resolved", None, "")
                    for year, end in ends.items()])
    with closing(storage.open()) as writer:
        writer.replace_year_end_changes("MINI", [
            YearEndChange(2021, ends[2021], 2022, date(2022, 1, 1), ends[2022])])

    answer = data_of(storage, panel("line", series(transform="yoy_growth")))

    assert values_of(answer["series"][0]) == [None, None]
    assert answer["gap"] == "The year end moved between FY2021 and FY2022, so no growth is given from one to the other."
    assert [note["kind"] for note in answer["gap_notes"]] == ["year_end"]


def test_no_growth_of_a_figure_read_from_a_document_is_given_across_a_change_of_year_end(storage):
    ends = {2019: date(2019, 6, 28), 2020: date(2021, 1, 1), 2021: date(2021, 12, 31)}
    store(storage, [LineItemValue("revenue", "FY", year, None, end, 100.0, "resolved", None, "")
                    for year, end in ends.items()])
    with closing(storage.open()) as writer:
        for year, value in ((2019, 100.0), (2020, 200.0), (2021, 220.0)):
            writer.add_text_figure("MINI", TextFigure(
                "stores", f"FY{year}", value, "count", "MINI/a.md", None, "0" * 64))

    answer = data_of(storage, panel("line", series("stores", "text_figure", transform="yoy_growth")))

    assert values_of(answer["series"][0]) == [None, None, pytest.approx(10.0)]
