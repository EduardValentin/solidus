import pytest

from fakes import InMemoryPanelStore
from solidus.panels.usecases.standard_panels import seed_standard_panels, STANDARD_PANELS
from solidus.panels.usecases.validation import described_template_panel

KEYS = ["tile_revenue", "revenue_and_margins", "returns", "cash_spent", "per_share", "income_statement"]


def seeded(store: InMemoryPanelStore) -> list[str]:
    return [panel.key for panel in store.panels_of_template(store.default_template().id)]


def test_the_seed_adds_each_standard_panel_once():
    store = InMemoryPanelStore()

    assert seed_standard_panels(store) == KEYS
    assert seed_standard_panels(store) == []
    assert seeded(store) == KEYS


def test_a_removed_standard_panel_does_not_come_back():
    store = InMemoryPanelStore()
    seed_standard_panels(store)
    store.delete_panel(store.panels_of_template(store.default_template().id)[0].id)

    assert seed_standard_panels(store) == []
    assert seeded(store) == KEYS[1:]


@pytest.mark.parametrize("payload", STANDARD_PANELS, ids=lambda payload: payload["key"])
def test_every_standard_panel_validates(payload):
    assert described_template_panel(payload).key == payload["key"]


def test_the_places_are_the_order_of_the_list():
    store = InMemoryPanelStore()
    seed_standard_panels(store)

    stored = store.panels_of_template(store.default_template().id)

    assert [(each.key, each.place) for each in stored] == [(key, place) for place, key in enumerate(KEYS, 1)]
    assert {each.key: each.level for each in stored} == dict.fromkeys(KEYS, "trend") | {"tile_revenue": "glance"}
