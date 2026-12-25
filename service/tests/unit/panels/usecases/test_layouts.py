import pytest

from fakes import InMemoryPanelStore
from solidus.panels.ports.facade import FigureName, GridPosition, PanelDescription, PanelOverride, SeriesSpec, StoredPanel
from solidus.panels.usecases.grid import below, settled
from solidus.panels.usecases.layouts import laid_out
from solidus.panels.usecases.standard_panels import seed_standard_panels


def revenue(key: str, position: GridPosition) -> PanelDescription:
    series = (SeriesSpec("revenue", figure=FigureName("line_item", "revenue")),)
    return PanelDescription(key, "line", key.title(), position, series)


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
    stored = store.save_company_panel("ALFA", revenue("sales", GridPosition(0, 0, 6, 4)))

    assert laid_out(store, "ALFA").panels == ({
        "id": stored.id, "key": "sales", "type": "line", "title": "Sales",
        "position": {"x": 0, "y": 0, "w": 6, "h": 4},
        "series": ({"key": "revenue", "label": None, "figure": {"source": "line_item", "name": "revenue"},
                    "formula": None, "inputs": {}, "unit": None, "transform": None, "period_type": None,
                    "axis": None, "role": None},),
        "stacked": False, "table": None, "argument": None,
        "origin": "company", "hidden": False, "broken": None,
    },)


def test_a_company_follows_its_own_template(store):
    other = store.add_template("Other")
    store.save_template_panel(store.default_template().id, revenue("standard", GridPosition(0, 0, 6, 4)))
    store.save_template_panel(other.id, revenue("other", GridPosition(0, 0, 6, 4)))
    store.follow("ALFA", other.id)

    assert keys(laid_out(store, "ALFA").panels) == ["other"]
    assert keys(laid_out(store, "BRAV").panels) == ["standard"]


def test_hiding_a_default_panel_affects_one_company(store):
    panel = store.save_template_panel(store.default_template().id, revenue("sales", GridPosition(0, 0, 6, 4)))
    store.override(PanelOverride("ALFA", panel.id, None, "Renamed", True))

    assert laid_out(store, "ALFA").panels == ()
    assert laid_out(store, "ALFA").hidden == ({"id": panel.id, "key": "sales", "title": "Renamed"},)
    assert keys(laid_out(store, "BRAV").panels) == ["sales"]
    assert laid_out(store, "BRAV").hidden == ()


def test_an_override_moves_and_renames_a_template_panel(store):
    panel = store.save_template_panel(store.default_template().id, revenue("sales", GridPosition(0, 0, 6, 4)))
    store.override(PanelOverride("ALFA", panel.id, GridPosition(6, 0, 6, 4), "Renamed", False))

    [shown] = laid_out(store, "ALFA").panels

    assert (shown["position"], shown["title"]) == ({"x": 6, "y": 0, "w": 6, "h": 4}, "Renamed")


def test_one_broken_panel_does_not_fail_the_layout(store):
    store.put(StoredPanel(90, store.default_template().id, None, "pie", GridPosition(0, 0, 6, 4),
                          {"type": "pie", "title": "Pie"}))
    store.save_company_panel("ALFA", revenue("sales", GridPosition(6, 0, 6, 4)))

    broken, sound = laid_out(store, "ALFA").panels

    assert broken["broken"].startswith("pie is not a panel type; use one of ")
    assert (broken["id"], broken["type"], broken["title"], broken["series"]) == (90, "pie", "Pie", [])
    assert sound["broken"] is None


def test_overlapping_panels_are_settled(store):
    standard = store.default_template().id
    store.save_company_panel("ALFA", revenue("own", GridPosition(0, 1, 6, 4)))
    store.save_template_panel(standard, revenue("first", GridPosition(0, 0, 6, 4)))
    store.save_template_panel(standard, revenue("beside", GridPosition(6, 0, 6, 4)))

    page = laid_out(store, "ALFA")

    assert [(each["key"], each["position"]["y"]) for each in page.panels] == [("first", 0), ("beside", 0), ("own", 4)]


def test_a_panel_moves_down_until_it_overlaps_none_before_it():
    placed = settled([GridPosition(0, 0, 6, 2), GridPosition(0, 4, 6, 4), GridPosition(0, 1, 6, 3),
                      GridPosition(6, 1, 6, 3)])

    assert [each.y for each in placed] == [0, 5, 2, 1]


def test_a_panel_with_no_position_goes_below_the_rest():
    assert below([GridPosition(6, 2, 6, 4), GridPosition(0, 0, 3, 2)], 3, 2) == GridPosition(0, 6, 3, 2)
    assert below([], 3, 2) == GridPosition(0, 0, 3, 2)
