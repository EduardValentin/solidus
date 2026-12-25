from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryStorage
from solidus.collection.usecases.facade import table_data_of
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import (
    BreakdownFigure,
    Company,
    FigureAddress,
    FigureSeries,
    LineItemValue,
    MetricValue,
    TextFigure,
)
from solidus.panels.ports.facade import FigureName, GridPosition, PanelRefused, SeriesSpec, StoredPanel
from solidus.panels.usecases.panel_data import panel_data
from solidus.panels.usecases.panel_rules import PANEL_TABLES
from solidus.panels.usecases.validation import (
    described_company_panel,
    described_panel,
    described_stored_panel,
    described_template_panel,
)

SOURCES = "line_item, metric, breakdown, text_figure, kpi, projection"
UNITS = "USD, shares, USD per share, percent, ratio, days, count"


class ListedFigures:
    def __init__(self, name: str, *figures: tuple[str, str, str]) -> None:
        self.name = name
        self.held = [FigureSeries(FigureAddress("MINI", name, figure, period_type), figure, unit, ())
                     for figure, period_type, unit in figures]
        self.reads = 0

    def series(self, address: FigureAddress) -> FigureSeries | None:
        self.reads += 1
        return next((each for each in self.held if each.address == address), None)

    def addresses(self, company: str) -> list[FigureSeries]:
        self.reads += 1
        return list(self.held)


def mini_sources() -> tuple[ListedFigures, ...]:
    return (
        ListedFigures("line_item", ("revenue", "FY", "USD"), ("revenue", "Q", "USD"), ("capex", "FY", "USD"),
                      ("diluted_shares", "FY", "shares")),
        ListedFigures("metric", ("roic_pct", "FY", "percent"), ("gross_margin_pct", "FY", "percent")),
        ListedFigures("breakdown", ("segments/Europe", "FY", "USD"), ("segments/North America", "FY", "USD")),
        ListedFigures("text_figure", ("store_count", "FY", "stores")),
    )


def series(name: str = "revenue", source: str = "line_item", **fields) -> dict:
    return {"key": name, "figure": {"source": source, "name": name}} | fields


def formula(text: str, *inputs: str, **fields) -> dict:
    return {"key": "computed", "label": "Computed", "unit": "percent", "formula": text,
            "inputs": {name: {"source": "line_item", "name": name} for name in inputs}} | fields


def panel(panel_type: str, *of_series: dict, **fields) -> dict:
    return {"key": "my_panel", "type": panel_type, "title": "My panel", "series": list(of_series)} | fields


def reasons_against(payload: dict) -> tuple[str, ...]:
    with pytest.raises(PanelRefused) as refused:
        described_company_panel(payload, "MINI", mini_sources())
    return refused.value.reasons


def test_a_valid_panel_is_described():
    payload = panel(
        "bar_line",
        series(axis="bar", period_type="Q"),
        formula("revenue / prior(revenue)", "revenue", axis="line"),
        position={"x": 0, "y": 2, "w": 6, "h": 4},
    )

    described = described_company_panel(payload, "MINI", mini_sources())

    assert described.position == GridPosition(0, 2, 6, 4)
    assert described.series == (
        SeriesSpec("revenue", figure=FigureName("line_item", "revenue"), axis="bar", period_type="Q"),
        SeriesSpec("computed", label="Computed", formula="revenue / prior(revenue)", unit="percent", axis="line",
                   inputs={"revenue": FigureName("line_item", "revenue")}),
    )


def test_a_returned_description_can_be_sent_back():
    returned = panel("line", series(label=None, inputs={}), id=4, origin="company", hidden=False, broken=None,
                     table=None, argument=None, stacked=False, position=None)

    assert described_company_panel(returned, "MINI", mini_sources()) == described_company_panel(
        panel("line", series()), "MINI", mini_sources())


def test_a_panel_over_an_unknown_figure_is_refused_and_names_it():
    payload = panel(
        "table",
        series("revenu"),
        series("roic_pct", "metric", period_type="Q"),
        series("regions", "breakdown", figure={"source": "breakdown", "name": "regions/*"}),
        formula("a / revenue", "revenue", "a"),
        series("price", "kpi"),
    )

    assert reasons_against(payload) == (
        "series revenu: MINI has no line_item figure named revenu",
        "series roic_pct: MINI has no metric figure named roic_pct with period type Q",
        "series regions: MINI has no breakdown figure named regions/*",
        "series computed: MINI has no line_item figure named a",
        "series price: MINI has no kpi figure named price",
    )


def test_a_figure_with_another_period_type_passes_when_the_series_is_not_pinned():
    sources = (ListedFigures("line_item", ("revenue", "Q", "USD")),)

    assert described_company_panel(panel("line", series()), "MINI", sources).key == "my_panel"


USD_AND_PERCENT = (series(), series("roic_pct", "metric"))
THREE_UNITS = (*USD_AND_PERCENT, series("diluted_shares"))
NO_SERIES_COUNT = "a {} panel takes {} to {} series and this one has {}"
CANNOT_DRAW = {
    "line": (panel("line", *THREE_UNITS), ("a line panel draws at most two units and these series have "
                                           "USD, percent, shares",)),
    "line, a company's own unit": (
        panel("line", *USD_AND_PERCENT, series("store_count", "text_figure")),
        ("a line panel draws at most two units and these series have USD, percent, stores",)),
    "line, none": (panel("line"), (NO_SERIES_COUNT.format("line", 1, 8, 0),)),
    "bar": (panel("bar", *USD_AND_PERCENT), ("a bar panel draws one unit and these series have USD, percent",)),
    "bar, after the transform": (
        panel("bar", series("roic_pct", "metric"), series(transform="index_100")),
        ("a bar panel draws one unit and these series have percent, index",)),
    "bar_line": (
        panel("bar_line", series(axis="bar"), series("roic_pct", "metric", axis="bar")),
        ("a bar_line panel needs at least one series with axis bar and one with axis line",
         "a bar_line panel draws one unit per axis and these series have USD, percent on axis bar")),
    "bar_line, no axis": (
        panel("bar_line", series(axis="bar"), series("capex", axis="line"), series("roic_pct", "metric")),
        ("series roic_pct: a bar_line series needs axis bar or line",)),
    "table": (
        panel("table", *(series(key=f"s{n}") for n in range(21))), (NO_SERIES_COUNT.format("table", 1, 20, 21),)),
    "figure": (panel("figure", series(), series("capex")), ("a figure panel takes exactly 1 series and this one has 2",)),
    "assumption_actual": (
        panel("assumption_actual", series(role="assumed"), series("roic_pct", "metric", role="assumed")),
        ("an assumption_actual panel needs one series with role assumed and one with role actual",
         "an assumption_actual panel draws one unit and these series have USD, percent")),
    "built_table": (panel("built_table", series(), table="returns"), ("a built_table panel takes no series",)),
    "built_table, unknown": (
        panel("built_table", table="projection_summary"),
        (f"projection_summary is not a table a panel can show; use one of {', '.join(PANEL_TABLES)}",)),
    "built_table, no quarter": (
        panel("built_table", table="quarter_results"),
        ("quarter_results needs argument: latest, or a quarter such as FY2026Q2",)),
    "built_table, needless argument": (
        panel("built_table", table="returns", argument="latest"), ("returns takes no argument",)),
    "another type's fields": (
        panel("line", series(axis="bar", role="actual"), stacked=True, table="returns"),
        ("series revenue: only a bar_line series takes axis",
         "series revenue: only an assumption_actual series takes role assumed or actual",
         "only a bar panel can be stacked",
         "only a built_table panel takes table and argument")),
}


@pytest.mark.parametrize("case", CANNOT_DRAW)
def test_each_type_refuses_what_it_cannot_draw(case):
    payload, reasons = CANNOT_DRAW[case]
    assert reasons_against(payload) == reasons


CAN_DRAW = {
    "line": panel("line", *USD_AND_PERCENT),
    "bar": panel("bar", series(), series("capex"), stacked=True),
    "bar_line": panel("bar_line", series(axis="bar"), series("roic_pct", "metric", axis="line")),
    "table": panel("table", *THREE_UNITS),
    "figure": panel("figure", series()),
    "assumption_actual": panel("assumption_actual", series(role="actual"), series("capex", role="assumed")),
    "built_table": panel("built_table", table="quarter_results", argument="FY2026Q2"),
}


@pytest.mark.parametrize("panel_type", CAN_DRAW)
def test_each_type_takes_what_it_can_draw(panel_type):
    assert described_company_panel(CAN_DRAW[panel_type], "MINI", mini_sources()).type == panel_type


def test_a_refusal_lists_every_reason_at_once():
    payload = panel(
        "line",
        series("revenu", transform="double", period_type="M"),
        series("roic_pct", "metrics"),
        {"key": "both", "figure": {"source": "line_item", "name": "revenue"}, "formula": "revenue"},
        formula("revenue / assets", "revenue", unit="euros"),
        series(unit="USD", colour="red"),
        series(key="revenue"),
        key="My Panel", title="", colour="red", position={"x": 8, "y": 0, "w": 6, "h": 4},
    )

    assert reasons_against(payload) == (
        "colour is not a field of a panel; use one of key, type, title, position, series, stacked, table, argument",
        "the key My Panel must be lower-case letters, digits and underscores, starting with a letter, "
        "such as revenue_growth",
        "the title must have 1 to 80 characters",
        "series revenu: double is not a transform; use one of yoy_growth, share_of_total, index_100, or leave it out",
        "series revenu: M is not a period type; use one of FY, Q, TTM, or leave it out",
        f"series roic_pct: metrics is not a figure source; use one of {SOURCES}",
        "series both: give a figure, or a formula with its inputs, and not both",
        f"series computed: a formula needs a label and a unit; use one of {UNITS}",
        "series computed: the formula names assets, which inputs does not hold",
        "series revenue: colour is not a field of a series; use one of key, label, figure, formula, inputs, unit, "
        "transform, period_type, axis, role",
        "series revenue: a figure has its own unit; leave unit out",
        "the series key revenue is used more than once; give each series its own key",
        "the position needs whole numbers with x and y of 0 or more, w and h of 1 or more, and x + w of at most 12",
        "series revenu: MINI has no line_item figure named revenu",
    )


def test_a_fixed_vocabulary_is_refused_before_any_figure_is_read():
    sources = mini_sources()
    payload = panel("pie", series("revenue", "ledger", transform="double"), table="secrets")

    with pytest.raises(PanelRefused) as refused:
        described_company_panel(payload, "MINI", sources)

    assert refused.value.reasons == (
        "pie is not a panel type; use one of line, bar, bar_line, table, figure, assumption_actual, built_table",
        f"series revenue: ledger is not a figure source; use one of {SOURCES}",
        "series revenue: double is not a transform; use one of yoy_growth, share_of_total, index_100, or leave it out",
        f"secrets is not a table a panel can show; use one of {', '.join(PANEL_TABLES)}",
    )
    assert [source.reads for source in sources] == [0, 0, 0, 0]


def test_a_template_panel_may_not_name_a_company_figure():
    allowed = panel("table", series(), series("roic_pct", "metric"),
                    series("segments", figure={"source": "breakdown", "name": "segments/*"}))
    refused_payload = panel(
        "table",
        series("store_count", "text_figure"),
        series("europe", figure={"source": "breakdown", "name": "segments/Europe"}),
        series("made_up"),
    )

    assert len(described_template_panel(allowed).series) == 3
    with pytest.raises(PanelRefused) as refused:
        described_template_panel(refused_payload)
    assert refused.value.reasons == tuple(
        f"series {key}: a template panel may name a line item, a metric or every member of a breakdown such as "
        f"segments/*, and {figure} is none of these"
        for key, figure in (("store_count", "text_figure store_count"), ("europe", "breakdown segments/Europe"),
                            ("made_up", "line_item made_up"))
    )


def test_a_malformed_formula_names_the_position():
    assert reasons_against(panel("line", formula("revenue / / 2", "revenue"))) == (
        'series computed: the formula is not valid: expected a number, a name, "-" or "(" at position 11',)


def test_a_formula_nested_too_deeply_is_refused():
    assert reasons_against(panel("line", formula("(" * 50_000 + "revenue", "revenue"))) == (
        "series computed: the formula is not valid: it is nested too deeply",)


def test_a_formula_input_may_not_name_every_member():
    every_member = {"segments": {"source": "breakdown", "name": "segments/*"}}

    assert reasons_against(panel("line", formula("segments * 2", inputs=every_member))) == (
        "series computed: a formula input names one member of a breakdown, such as segments/North America, "
        "not segments/*",)


def test_shares_need_something_to_be_a_share_of():
    of_total = {"transform": "share_of_total"}
    refused = ("share_of_total needs at least two series, or one series that names every member of a breakdown",)

    assert reasons_against(panel("line", series(**of_total), series("capex"))) == refused
    every_member = series("segments", figure={"source": "breakdown", "name": "segments/*"}, **of_total)
    assert described_company_panel(panel("line", every_member), "MINI", mini_sources())


SHAPELESS = {
    "nothing": ({}, 3),
    "series is text": (panel("line", series="revenue"), 1),
    "a series is text": (panel("line", "revenue"), 1),
    "values of the wrong kind": (
        {"key": 1, "type": ["line"], "title": 5, "stacked": "yes", "position": "top", "table": {}, "argument": [],
         "series": [{"key": {}, "label": 3, "figure": "revenue", "transform": [], "period_type": {}, "axis": [],
                     "role": {}, "unit": []},
                    {"key": "b", "formula": 4, "inputs": "revenue"},
                    {"key": "c", "figure": {"source": [], "name": "revenue"}},
                    {"key": "d", "figure": {"source": "metric", "name": 4}}]}, 10),
    "a position in fractions": (panel("line", series(), position={"x": 0.5, "y": 0, "w": True, "h": 4}), 1),
    "a position without a height": (panel("line", series(), position={"x": 0, "y": 0, "w": 4}), 1),
    "an argument that is no text": (panel("built_table", table="quarter_results", argument=5), 1),
    "a table that is no text": (panel("built_table", table=["returns"]), 1),
}


@pytest.mark.parametrize("case", SHAPELESS)
def test_a_payload_of_any_shape_is_refused_with_reasons(case):
    payload, least = SHAPELESS[case]
    assert len(reasons_against(payload)) >= least


@pytest.mark.parametrize("row", [{"y": 10_001, "h": 4}, {"y": 0, "h": 3_000_000_000}])
def test_a_position_too_far_down_to_store_is_refused(row):
    payload = panel("line", series(), position={"x": 0, "w": 6, **row})

    assert reasons_against(payload) == ("the position needs y and h of at most 10000",)


@pytest.mark.parametrize("payload", [
    panel("line", series(), title="a\x00b"),
    panel("line", series(label="a\ud800")),
    panel("line", formula("revenue", "revenue", inputs={"\x00": {"source": "line_item", "name": "revenue"}})),
], ids=["a NUL character", "half of a surrogate pair", "a name in inputs"])
def test_text_that_cannot_be_stored_is_refused(payload):
    assert reasons_against(payload) == (
        "a panel's text may not hold a NUL character or an unpaired surrogate; send plain text",)


def test_a_stored_panel_is_described_without_reading_a_figure():
    stored = StoredPanel(7, None, "MINI", "gone", GridPosition(0, 0, 6, 4),
                         {"type": "line", "title": "Gone", "series": [series("removed_metric", "metric")]})

    described = described_stored_panel(stored)

    assert (described.key, described.position) == ("gone", GridPosition(0, 0, 6, 4))
    assert described_panel(panel("line", series("removed_metric", "metric"))).series == described.series


def test_a_stored_panel_that_no_longer_validates_is_refused():
    stored = StoredPanel(7, None, "MINI", "old", GridPosition(0, 0, 6, 4), {"type": "pie", "title": "Old", "series": []})

    with pytest.raises(PanelRefused, match="^pie is not a panel type; use one of "):
        described_stored_panel(stored)


MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
Quarter = tuple[int, int]


def no_table(company: str, spec: str) -> dict:
    raise AssertionError(f"no table was expected, and {spec} was asked for {company}")


@pytest.fixture
def storage() -> InMemoryStorage:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(MINI, datetime(2026, 12, 6, tzinfo=UTC))
    return storage


def annual(name: str, values: dict[int, float | None], status: str = "resolved") -> list[LineItemValue]:
    return [LineItemValue(name, "FY", year, None, date(year, 12, 31), value, status, None, "")
            for year, value in values.items()]


def quarterly(name: str, values: dict[Quarter, float]) -> list[LineItemValue]:
    return [LineItemValue(name, "Q", year, quarter, date(year, 3 * quarter, 30), value, "resolved", None, "")
            for (year, quarter), value in values.items()]


def members(breakdown: str, values: dict[str, dict[int, float]]) -> list[BreakdownFigure]:
    return [BreakdownFigure(breakdown, name, position, year, date(year, 12, 31), value, None, None)
            for position, (name, by_year) in enumerate(values.items()) for year, value in by_year.items()]


def store(storage: InMemoryStorage, *values: Sequence[LineItemValue], metrics: Sequence[MetricValue] = (),
          breakdowns: Sequence[BreakdownFigure] = ()) -> None:
    with closing(storage.open()) as writer:
        writer.replace_values("MINI", [each for of_name in values for each in of_name])
        writer.replace_metrics("MINI", metrics)
        writer.replace_breakdown_figures("MINI", breakdowns)


def data_of(storage: InMemoryStorage, payload: dict, *, period_type: str = "FY", limit: int = 40,
            table_data: Callable[[str, str], dict] = no_table, title: str | None = None) -> dict:
    described = {name: value for name, value in payload.items() if name not in ("key", "position")}
    stored = StoredPanel(7, 1, None, payload["key"], GridPosition(0, 0, 6, 4), described)
    with closing(storage.open_read_only()) as reader, reader.transaction():
        return panel_data(stored, company="MINI", reader=reader, sources=store_figure_sources(reader),
                          table_data=table_data, period_type=period_type, limit=limit, title=title)


def labels(answer: dict) -> list[str]:
    return [period["label"] for period in answer["periods"]]


def values_of(one_series: dict) -> list[float | None]:
    return [point["value"] for point in one_series["points"]]


def test_a_panel_answers_with_its_figures(storage):
    store(storage, annual("revenue", {2025: 900e6, 2026: 1_000e6}), annual("inventory", {2026: None}, "not_reported"))

    answer = data_of(storage, panel("table", series(), series("inventory", label="Stock")), title="Renamed")

    assert answer == {
        "panel_id": 7, "company": "MINI", "type": "table", "title": "Renamed", "period_type": "FY",
        "follows_period_switch": True,
        "periods": [
            {"fiscal_year": 2025, "fiscal_quarter": None, "period_end": "2025-12-31", "label": "FY2025"},
            {"fiscal_year": 2026, "fiscal_quarter": None, "period_end": "2026-12-31", "label": "FY2026"},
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
        "table": None, "unavailable": None,
    }


def test_a_series_whose_figure_is_gone_is_returned_as_missing_with_the_reason(storage):
    store(storage, annual("revenue", {2026: 1_000.0}))

    answer = data_of(storage, panel("table", series(), series("capex"), formula("revenue - capex", "revenue", "capex")))

    reason = "MINI has no line_item figure named capex with period type FY"
    assert [each["missing"] for each in answer["series"]] == [None, reason, reason]
    assert values_of(answer["series"][0]) == [1_000.0]
    assert answer["series"][1]["points"] == [{"value": None, "status": "unmapped", "text": "—"}]
    assert answer["unavailable"] is None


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

    plain = data_of(storage, panel("bar", every_member))
    shares = data_of(storage, panel("bar", every_member | {"transform": "share_of_total"}))
    quarters = data_of(storage, panel("bar", every_member), period_type="Q")

    assert [(each["key"], each["label"], each["figure"]["name"], values_of(each)) for each in plain["series"]] == [
        ("by_segment/Europe", "Europe", "segments/Europe", [40.0, 25.0]),
        ("by_segment/North America", "North America", "segments/North America", [60.0, 75.0]),
    ]
    assert [(each["unit"], values_of(each)) for each in shares["series"]] == [
        ("percent", [40.0, 25.0]), ("percent", [60.0, 75.0])]
    assert [each["missing"] for each in quarters["series"]] == [
        "MINI has no breakdown figure named segments/* with period type Q"]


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
    assert answer["periods"] == []
    assert [each["points"] for each in answer["series"]] == [[], []]


def test_a_broken_panel_answers_with_its_reason(storage):
    answer = data_of(storage, panel("pie", series()))

    assert answer["unavailable"].startswith("pie is not a panel type; use one of ")
    assert (answer["type"], answer["series"], answer["table"]) == ("pie", [], None)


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


def test_the_latest_quarter_is_resolved_when_data_is_asked_for(storage):
    latest = panel("built_table", table="quarter_results", argument="latest")
    named = panel("built_table", table="quarter_results", argument="FY2025Q1")
    asked = []

    def table_data(company: str, spec: str) -> dict:
        asked.append((company, spec))
        return {"name": "quarter_results"}

    assert data_of(storage, latest, table_data=table_data)["unavailable"] == "MINI has no stored quarter"
    store(storage, annual("revenue", {2027: 1.0}), quarterly("revenue", {(2025, 4): 1.0, (2026, 1): 1.0}))
    data_of(storage, latest, table_data=table_data)
    store(storage, quarterly("revenue", {(2026, 1): 1.0}), metrics=[MetricValue("eps", "Q", 2026, 2, 1.0, ())])
    data_of(storage, latest, table_data=table_data)
    data_of(storage, named, table_data=table_data)

    assert asked == [("MINI", "quarter_results FY2026Q1"), ("MINI", "quarter_results FY2026Q2"),
                     ("MINI", "quarter_results FY2025Q1")]
