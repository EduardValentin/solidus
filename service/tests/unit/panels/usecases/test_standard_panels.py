import pytest

from fakes import InMemoryPanelStore
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.report_tables import table_data_of
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.panels.usecases.facade import PanelService, seed_standard_panels
from solidus.panels.usecases.panel_rules import with_defaults
from solidus.panels.usecases.standard_panels import STANDARD_PANELS
from solidus.panels.usecases.validation import described_template_panel

TILES = ["tile_revenue", "tile_operating_margin", "tile_roic", "tile_fcf"]
KEYS = [
    "revenue_and_margins", *TILES, "cash_and_long_term_debt", "latest_quarter", "growth", "returns", "per_share", "returns_table",
    "compound_growth", "debt", "free_cash_flow", "cash_spent", "cash_spent_table", "revenue_by_segment",
    "revenue_by_product", "revenue_by_channel", "revenue_by_region", "income_statement", "balance_sheet",
    "cash_flow", "quarterly_results", "peer_growth", "peer_margins", "peer_returns", "insider_transactions",
]
FIRST_SIX = ["tile_revenue", "revenue_and_margins", "returns", "cash_spent", "per_share", "income_statement"]


def standard(store: InMemoryPanelStore):
    return store.panels_of_template(store.default_template().id)


def seeded(store: InMemoryPanelStore) -> list[str]:
    return [panel.key for panel in standard(store)]


def test_the_first_seed_adds_exactly_the_standard_panels():
    store = InMemoryPanelStore()

    assert seed_standard_panels(store) == KEYS
    assert seed_standard_panels(store) == []
    assert seeded(store) == KEYS


def test_the_seed_adds_the_new_panels_to_a_template_that_has_the_first_six():
    store = InMemoryPanelStore()
    template = store.default_template().id
    for payload in STANDARD_PANELS:
        if payload["key"] in FIRST_SIX:
            panel = with_defaults(described_template_panel(payload))
            store.save_template_panel(template, panel, KEYS.index(panel.key) + 1)
            store.mark_seeded(panel.key)
    before = standard(store)

    assert seed_standard_panels(store) == [key for key in KEYS if key not in FIRST_SIX]
    assert [each for each in standard(store) if each.key in FIRST_SIX] == before
    assert [each.key for each in sorted(standard(store), key=lambda each: each.place)] == KEYS


def test_a_removed_standard_panel_does_not_come_back():
    store = InMemoryPanelStore()
    seed_standard_panels(store)
    store.delete_panel(standard(store)[0].id)

    assert seed_standard_panels(store) == []
    assert seeded(store) == KEYS[1:]


@pytest.mark.parametrize("payload", STANDARD_PANELS, ids=lambda payload: payload["key"])
def test_every_standard_panel_validates(payload):
    assert described_template_panel(payload).key == payload["key"]


def test_the_places_are_the_order_of_the_list():
    store = InMemoryPanelStore()
    seed_standard_panels(store)

    stored = standard(store)

    assert [(each.key, each.place) for each in stored] == [(key, place) for place, key in enumerate(KEYS, 1)]
    assert {each.key: each.level for each in stored} == (
        dict.fromkeys(KEYS, "trend") | dict.fromkeys(TILES, "glance")
        | dict.fromkeys(["income_statement", "balance_sheet", "cash_flow", "quarterly_results"], "all_data"))


def test_every_standard_panel_resolves_for_nike(context_nike):
    collect_company(context_nike, ticker="NKE")
    store = InMemoryPanelStore()
    seed_standard_panels(store)
    service = PanelService(store, context_nike.storage, store_figure_sources,
                           lambda company, spec: table_data_of(context_nike, company, spec),
                           lambda company, specs: {}, lambda reader, company: [])

    answers = {each.key: service.panel_data(ticker="NKE", panel_id=each.id, period_type="FY", limit=40)
               for each in standard(store)}

    assert [key for key, answer in answers.items()
            if answer["unavailable"] or any(series["missing"] for series in answer["series"])
            ] == ["revenue_by_region"]
    assert [(s["key"], s["axis"]) for s in answers["revenue_and_margins"]["series"]] == [
        ("revenue", "bar"), ("net_income", "bar"), ("gross_margin_pct", "line"), ("net_margin_pct", "line")]
    assert [s["key"] for s in answers["cash_and_long_term_debt"]["series"]] == ["cash", "long_term_debt"]
    assert all(answer["table"] or answer["series"] for answer in answers.values())
    assert [key for key, answer in answers.items() if answer["type"] == "built_table" and answer["headline"] is None
            ] == ["compound_growth", "peer_growth", "peer_margins", "peer_returns", "insider_transactions"]
    assert {key: answers[key]["table"]["name"] for key in answers if answers[key]["members"]} == {
        key: key for key in ("revenue_by_segment", "revenue_by_product", "revenue_by_channel")}
