from dataclasses import replace
from typing import get_args

import pytest

from fakes import InMemoryPanelStore
from solidus.panels.ports.facade import FigureName, PanelDescription, PanelOverride, PanelType, SeriesSpec, StoredPanel
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.layouts import CompanyLayout, laid_out as laid_out_with
from solidus.panels.usecases.panel_rules import PANEL_RULES, sizes_of
from solidus.panels.usecases.standard_panels import seed_standard_panels, STANDARD_PANELS


def test_the_layout_exposes_every_supported_panel_type() -> None:
    assert set(get_args(PanelType)) == set(PANEL_RULES)


def revenue(key: str) -> PanelDescription:
    series = (SeriesSpec("revenue", figure=FigureName("line_item", "revenue")),)
    return PanelDescription(key, "line", key.title(), "trend", series, tab="overview")


def segments(*, stacked: bool) -> PanelDescription:
    series = (SeriesSpec("segments", figure=FigureName("breakdown", "segments/*")),)
    return PanelDescription("segments", "bar", "Segments", "trend", series, stacked, tab="overview")


def widths(sizes: dict) -> list[int]:
    return [sizes[level]["w"] for level in ("glance", "trend", "all_data")]


def laid_out(store: InMemoryPanelStore, company: str) -> CompanyLayout:
    return laid_out_with(store, company, HeldFigures((), company))


def keys(panels) -> list[str]:
    return [panel["key"] for panel in panels]


@pytest.fixture
def store() -> InMemoryPanelStore:
    return InMemoryPanelStore()


def test_a_company_starts_with_the_default_layout(store):
    added = seed_standard_panels(store)

    page = laid_out(store, "ALFA")

    assert page.template == store.default_template()
    assert keys(page.panels) == [each["key"] for each in STANDARD_PANELS] == added
    assert {(each["origin"], each["hidden"], each["broken"]) for each in page.panels} == {("template", False, None)}
    assert page.hidden == ()


def test_a_returned_panel_holds_its_whole_description(store):
    stored = store.save_company_panel("ALFA", revenue("sales"))

    assert laid_out(store, "ALFA").panels == ({
        "id": stored.id, "key": "sales", "type": "line", "title": "Sales",
        "level": "trend",
        "tab": "overview",
        "basis": "annual",
        "sizes": {"glance": {"w": 3}, "trend": {"w": 8}, "all_data": {"w": 12}},
        "series": ({"key": "revenue", "label": None, "figure": {"source": "line_item", "name": "revenue"},
                    "formula": None, "inputs": {}, "unit": None, "transform": None, "period_type": None,
                    "axis": None, "role": None},),
        "stacked": False, "table": None, "argument": None,
        "origin": "company", "hidden": False, "broken": None,
    },)


def test_a_company_follows_its_own_template(store):
    other = store.create_template("Other")
    store.save_template_panel(store.default_template().id, revenue("standard"), 1)
    store.save_template_panel(other.id, revenue("other"), 1)
    store.follow_template("ALFA", other.id)

    assert keys(laid_out(store, "ALFA").panels) == ["other"]
    assert keys(laid_out(store, "BRAV").panels) == ["standard"]


def test_hiding_a_default_panel_affects_one_company(store):
    panel = store.save_template_panel(store.default_template().id, revenue("sales"), 1)
    store.save_override(PanelOverride("ALFA", panel.id, None, None, "Renamed", True))

    assert laid_out(store, "ALFA").panels == ()
    assert laid_out(store, "ALFA").hidden == (
        {"id": panel.id, "key": "sales", "title": "Renamed", "level": "trend", "tab": "overview"},)
    assert keys(laid_out(store, "BRAV").panels) == ["sales"]
    assert laid_out(store, "BRAV").hidden == ()


def test_the_defaults_name_every_panel_whatever_the_company_changed(store):
    standard = store.default_template().id
    second = store.save_template_panel(standard, revenue("second"), 2)
    first = store.save_template_panel(standard, revenue("first"), 1)
    own = store.save_company_panel("ALFA", replace(revenue("own"), level="all_data"))
    store.save_override(PanelOverride("ALFA", second.id, 1, "all_data", None, False))
    store.save_override(PanelOverride("ALFA", first.id, None, "glance", None, True))

    page = laid_out(store, "ALFA")

    assert page.defaults == tuple(
        {"id": each.id, "level": "trend", "tab": "overview"} for each in (first, second, own))
    assert [each["level"] for each in page.hidden] == ["glance"]


def test_an_override_gives_a_level_and_a_title(store):
    panel = store.save_template_panel(store.default_template().id, revenue("sales"), 1)
    store.save_override(PanelOverride("ALFA", panel.id, None, "all_data", "Renamed", False))

    [shown], [elsewhere] = laid_out(store, "ALFA").panels, laid_out(store, "BRAV").panels

    assert (shown["level"], shown["title"]) == ("all_data", "Renamed")
    assert (elsewhere["level"], elsewhere["title"]) == ("trend", "Sales")


def test_one_broken_panel_does_not_fail_the_layout(store):
    store.put(StoredPanel(90, store.default_template().id, None, "pie", 1, "trend", "overview",
                          {"type": "pie", "title": "Pie"}))
    store.save_company_panel("ALFA", revenue("sales"))

    broken, sound = laid_out(store, "ALFA").panels

    assert broken["broken"].startswith("pie is not a panel type; use one of ")
    assert (broken["id"], broken["type"], broken["title"], broken["series"]) == (90, "pie", "Pie", [])
    assert sound["broken"] is None


def test_the_template_comes_first_then_the_companys_own(store):
    standard = store.default_template().id
    first = store.save_company_panel("ALFA", revenue("own"))
    store.save_template_panel(standard, revenue("second"), 2)
    store.save_template_panel(standard, revenue("first"), 1)
    store.save_company_panel("ALFA", revenue("own_later"))

    assert first.place == 1
    assert keys(laid_out(store, "ALFA").panels) == ["first", "second", "own", "own_later"]


def test_an_arranged_page_puts_a_later_template_panel_after_the_arranged_ones(store):
    standard = store.default_template().id
    first, second = (store.save_template_panel(standard, revenue(key), place)
                     for place, key in enumerate(("first", "second"), 1))
    store.save_company_panel("ALFA", revenue("own"))
    store.save_override(PanelOverride("ALFA", second.id, 1, None, None, False))
    store.save_override(PanelOverride("ALFA", first.id, 9, None, None, False))
    store.save_template_panel(standard, revenue("gained_last"), 4)
    store.save_template_panel(standard, revenue("gained"), 2)

    assert keys(laid_out(store, "ALFA").panels) == ["second", "own", "first", "gained", "gained_last"]
    assert keys(laid_out(store, "BRAV").panels) == ["first", "second", "gained", "gained_last"]


def test_a_level_alone_does_not_arrange_a_page(store):
    standard = store.default_template().id
    store.save_template_panel(standard, revenue("first"), 1)
    second = store.save_template_panel(standard, revenue("second"), 2)
    store.save_company_panel("ALFA", revenue("own"))
    store.save_override(PanelOverride("ALFA", second.id, None, "all_data", None, False))

    assert keys(laid_out(store, "ALFA").panels) == ["first", "second", "own"]


def test_a_place_on_another_template_does_not_arrange_this_page(store):
    elsewhere = store.save_template_panel(store.create_template("Other").id, revenue("elsewhere"), 1)
    store.save_template_panel(store.default_template().id, revenue("first"), 30)
    store.save_company_panel("ALFA", revenue("own"))
    store.save_override(PanelOverride("ALFA", elsewhere.id, 1, None, None, False))

    assert keys(laid_out(store, "ALFA").panels) == ["first", "own"]


@pytest.mark.parametrize(("panel_type", "table", "tab", "trend"), [
    ("line", None, "growth-returns", 6),
    ("bar", None, "growth-returns", 6),
    ("bar_line", None, "cash-debt", 6),
    ("assumption_actual", None, "growth-returns", 6),
    ("figure", None, "growth-returns", 6),
    ("table", None, "growth-returns", 12),
    ("built_table", "income_statement", "statements", 12),
    ("bar_line", None, "overview", 8),
    ("figure", None, "overview", 6),
    ("built_table", "quarter_results", "overview", 4),
    ("built_table", "quarter_results", "statements", 12),
    ("built_table", "income_statement", "overview", 12),
])
def test_a_panel_is_as_wide_as_its_type_and_tab_ask(panel_type, table, tab, trend):
    answered = sizes_of(PanelDescription("sales", panel_type, "Sales", table=table), tab)

    assert [answered[level].w for level in ("glance", "trend", "all_data")] == [3, trend, 12]


@pytest.mark.parametrize(("stacked", "width"), [(True, 12), (False, 6)])
def test_a_stacked_bar_is_full_width_at_trend(store, stacked, width):
    store.save_company_panel("ALFA", replace(segments(stacked=stacked), tab="sales-mix"))

    [shown] = laid_out(store, "ALFA").panels

    assert widths(shown["sizes"]) == [3, width, 12]


def test_a_panel_is_sized_for_the_tab_it_was_moved_to(store):
    stored = store.save_template_panel(store.default_template().id, revenue("sales"), 1)
    store.save_override(PanelOverride("ALFA", stored.id, tab="growth-returns"))

    [shown] = laid_out(store, "ALFA").panels

    assert widths(shown["sizes"]) == [3, 6, 12]


@pytest.mark.parametrize(("panel_type", "trend"), [("line", 8), ("pie", 12)])
def test_a_broken_panel_answers_a_level_and_sizes(store, panel_type, trend):
    store.put(StoredPanel(90, None, "ALFA", "old", 1, "all_data", "overview", {"type": panel_type, "title": "", "series": "gone"}))

    [shown] = laid_out(store, "ALFA").panels

    assert shown["broken"] and shown["level"] == "all_data"
    assert widths(shown["sizes"]) == [3, trend, 12]
