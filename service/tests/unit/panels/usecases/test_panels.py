import pytest

from solidus.kernel.facade import FigureAddress, FigureSeries
from solidus.panels.ports.facade import FigureName, GridPosition, PanelRefused, SeriesSpec, StoredPanel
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
