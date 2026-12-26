import pytest

from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import MetricValue
from solidus.panels.usecases.basis import basis_of
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.latest_periods import latest_periods
from solidus.panels.usecases.validation import described_template_panel
from support.panel_figures import annual, data_of, formula, members, panel, quarterly, series, store

ROIC = series("roic_pct", "metric")
SEGMENTS = {"key": "segments", "figure": {"source": "breakdown", "name": "segments/*"}}


@pytest.fixture
def filled(storage):
    store(storage, annual("revenue", {2025: 90.0, 2026: 100.0}), quarterly("revenue", {(2026, 4): 30.0}),
          annual("capex", {2026: 5.0}), metrics=[MetricValue("roic_pct", "FY", 2026, None, 21.0, ())],
          breakdowns=members("segments", {"Europe": {2026: 100.0}}))
    return storage


@pytest.mark.parametrize("payload, basis", [
    (panel("line", series(), ROIC), "switches"),
    (panel("line", series(period_type="FY"), ROIC), "annual"),
    (panel("line", series(period_type="Q")), "quarterly"),
    (panel("figure", ROIC), "annual"),
    (panel("line", formula("revenue / prior(revenue)", "revenue")), "switches"),
    (panel("line", formula("capex / revenue", "capex", "revenue")), "annual"),
    (panel("bar", SEGMENTS), "annual"),
    (panel("line", series("goodwill")), "annual"),
    (panel("built_table", table="income_statement"), "annual"),
    (panel("built_table", table="quarterly_results"), "quarterly"),
    (panel("built_table", table="quarter_results", argument="latest"), "quarterly"),
    (panel("built_table", table="cash_flow_as_presented"), "as_filed"),
    (panel("built_table", table="insider_transactions"), "trades"),
    (panel("built_table", table="peer_growth"), "annual"),
])
def test_a_panel_says_what_its_periods_are(filled, payload, basis):
    reader = filled.open_read_only()

    assert basis_of(described_template_panel(payload), HeldFigures(store_figure_sources(reader), "MINI")) == basis


@pytest.mark.parametrize("asked", ["Q", "TTM"])
def test_a_panel_with_only_annual_figures_answers_with_its_annual_data(filled, asked):
    answer = data_of(filled, panel("figure", ROIC), period_type=asked)

    assert answer == data_of(filled, panel("figure", ROIC))
    assert (answer["period_type"], answer["follows_period_switch"]) == ("FY", False)
    assert [each["label"] for each in answer["periods"]] == ["FY2026"]


def test_a_breakdown_asked_for_quarters_answers_with_its_years(filled):
    answer = data_of(filled, panel("bar", SEGMENTS), period_type="Q", table_data=lambda company, spec: {"name": spec})

    assert (answer["period_type"], answer["unavailable"]) == ("FY", None)
    assert [each["label"] for each in answer["members"]] == ["Europe"]


def test_a_panel_that_switches_answers_with_what_was_asked(filled):
    answer = data_of(filled, panel("line", series(), ROIC), period_type="Q")

    assert (answer["period_type"], answer["follows_period_switch"]) == ("Q", True)
    assert [each["missing"] for each in answer["series"]] == [None, "MINI has no quarterly figure for this."]


def test_the_latest_periods_carry_their_label_and_end(filled):
    assert latest_periods(filled.open_read_only(), "MINI") == {
        "FY": {"label": "FY2026", "period_end": "2026-12-31"}, "Q": {"label": "FY2026 Q4", "period_end": "2026-12-30"}}


def test_a_company_without_quarters_has_no_latest_quarter(storage):
    store(storage, annual("revenue", {2026: 100.0}))

    assert latest_periods(storage.open_read_only(), "MINI")["Q"] is None
