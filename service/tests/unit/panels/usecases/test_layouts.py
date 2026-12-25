import pytest

from fakes import InMemoryPanelStore
from solidus.panels.ports.facade import FigureName, PanelDescription, PanelOverride, SeriesSpec, StoredPanel
from solidus.panels.usecases.layouts import laid_out
from solidus.panels.usecases.standard_panels import seed_standard_panels


def revenue(key: str) -> PanelDescription:
    series = (SeriesSpec("revenue", figure=FigureName("line_item", "revenue")),)
    return PanelDescription(key, "line", key.title(), "trend", series)


def keys(panels) -> list[str]:
    return [panel["key"] for panel in panels]


@pytest.fixture
def store() -> InMemoryPanelStore:
    return InMemoryPanelStore()


def test_a_company_starts_with_the_default_layout(store):
    added = seed_standard_panels(store)

    page = laid_out(store, "ALFA")

    assert page.template == store.default_template()
    assert keys(page.panels) == ["tile_revenue", "revenue_and_margins", "returns", "cash_spent", "per_share",
                                 "income_statement"] == added
    assert {(each["origin"], each["hidden"], each["broken"]) for each in page.panels} == {("template", False, None)}
    assert page.hidden == ()


def test_a_returned_panel_holds_its_whole_description(store):
    stored = store.save_company_panel("ALFA", revenue("sales"))

    assert laid_out(store, "ALFA").panels == ({
        "id": stored.id, "key": "sales", "type": "line", "title": "Sales",
        "level": "trend",
        "series": ({"key": "revenue", "label": None, "figure": {"source": "line_item", "name": "revenue"},
                    "formula": None, "inputs": {}, "unit": None, "transform": None, "period_type": None,
                    "axis": None, "role": None},),
        "stacked": False, "table": None, "argument": None,
        "origin": "company", "hidden": False, "broken": None,
    },)


def test_a_company_follows_its_own_template(store):
    other = store.add_template("Other")
    store.save_template_panel(store.default_template().id, revenue("standard"), 1)
    store.save_template_panel(other.id, revenue("other"), 1)
    store.follow("ALFA", other.id)

    assert keys(laid_out(store, "ALFA").panels) == ["other"]
    assert keys(laid_out(store, "BRAV").panels) == ["standard"]


def test_hiding_a_default_panel_affects_one_company(store):
    panel = store.save_template_panel(store.default_template().id, revenue("sales"), 1)
    store.save_override(PanelOverride("ALFA", panel.id, None, None, "Renamed", True))

    assert laid_out(store, "ALFA").panels == ()
    assert laid_out(store, "ALFA").hidden == ({"id": panel.id, "key": "sales", "title": "Renamed"},)
    assert keys(laid_out(store, "BRAV").panels) == ["sales"]
    assert laid_out(store, "BRAV").hidden == ()


def test_an_override_gives_a_level_and_a_title(store):
    panel = store.save_template_panel(store.default_template().id, revenue("sales"), 1)
    store.save_override(PanelOverride("ALFA", panel.id, None, "all_data", "Renamed", False))

    [shown], [elsewhere] = laid_out(store, "ALFA").panels, laid_out(store, "BRAV").panels

    assert (shown["level"], shown["title"]) == ("all_data", "Renamed")
    assert (elsewhere["level"], elsewhere["title"]) == ("trend", "Sales")


def test_one_broken_panel_does_not_fail_the_layout(store):
    store.put(StoredPanel(90, store.default_template().id, None, "pie", 1, "trend",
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
