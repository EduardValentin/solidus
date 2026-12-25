import pytest

from fakes import InMemoryPanelStore, seeded_panels
from solidus.panels.ports.facade import PanelOverride, PanelRefused
from solidus.panels.usecases.facade import PanelService


def layout(service: PanelService, ticker: str = "ALFA") -> dict:
    return service.company_layout(ticker=ticker, limit=200, offset=0)


def shown(service: PanelService, key: str, ticker: str = "ALFA") -> dict:
    return next(each for each in layout(service, ticker)["panels"] if each["key"] == key)


def arrange(service: PanelService, *entries: tuple[object, object]) -> dict:
    return service.arrange_layout(
        ticker="ALFA", panels=[{"panel_id": panel_id, "level": level} for panel_id, level in entries])


def own_panel(service: PanelService, key: str = "sales", ticker: str = "ALFA") -> dict:
    return service.save_panel(ticker=ticker, panel={
        "key": key, "type": "figure", "title": "Sales",
        "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]})


def standard_levels(store: InMemoryPanelStore) -> list[str]:
    return [each.level for each in store.panels_of_template(store.default_template().id)]


def test_a_level_is_saved_for_one_company():
    store, service = seeded_panels("ALFA", "BRAV")
    before, levels = layout(service, "BRAV"), standard_levels(store)

    answer = arrange(service, (shown(service, "returns")["id"], "all_data"))

    assert answer == layout(service)
    assert shown(service, "returns")["level"] == "all_data"
    assert layout(service, "BRAV") == before
    assert standard_levels(store) == levels


def test_an_override_keeps_its_place_title_and_hidden_flag():
    store, service = seeded_panels("ALFA")
    panel_id = shown(service, "returns")["id"]
    store.save_override(PanelOverride("ALFA", panel_id, 40, None, "Payback", True))

    arrange(service, (panel_id, "glance"))

    assert store.overrides("ALFA") == [PanelOverride("ALFA", panel_id, 40, "glance", "Payback", True)]


def test_an_own_panels_level_is_saved_in_its_row():
    store, service = seeded_panels("ALFA")
    panel_id = own_panel(service)["id"]

    arrange(service, (panel_id, "trend"))

    assert store.panel(panel_id).level == "trend"
    assert store.overrides("ALFA") == []


def test_every_reason_is_listed():
    store, service = seeded_panels("ALFA", "BRAV")
    returns, per_share = shown(service, "returns")["id"], shown(service, "per_share")["id"]
    theirs = own_panel(service, ticker="BRAV")["id"]

    with pytest.raises(PanelRefused) as refused:
        arrange(service, (returns, "all_data"), (999, "trend"), (theirs, "trend"), (per_share, "huge"),
                ("seven", "trend"), (returns, "glance"), (returns, "glance"))

    assert refused.value.reasons == (
        "panel 999 is not on ALFA's page",
        f"panel {theirs} is not on ALFA's page",
        "panel per_share: level must be one of glance, trend, all_data",
        "panel seven is not on ALFA's page",
        f"the same panel is named twice: {returns}",
    )
    assert store.overrides("ALFA") == []


@pytest.mark.parametrize("entry", [{}, {"panel_id": True, "level": "trend"}, {"panel_id": [1], "level": "trend"}])
def test_an_entry_without_a_panel_number_is_not_on_the_page(entry):
    _, service = seeded_panels("ALFA")

    with pytest.raises(PanelRefused, match="is not on ALFA's page"):
        service.arrange_layout(ticker="ALFA", panels=[entry])


def test_a_missing_level_is_refused():
    _, service = seeded_panels("ALFA")
    panel_id = shown(service, "returns")["id"]

    with pytest.raises(PanelRefused, match="^panel returns: level must be one of"):
        service.arrange_layout(ticker="ALFA", panels=[{"panel_id": panel_id}])


def test_the_same_call_twice_changes_nothing_further():
    store, service = seeded_panels("ALFA")
    own, standard = own_panel(service)["id"], shown(service, "returns")["id"]

    first = arrange(service, (standard, "all_data"), (own, "trend"))
    stored = (store.overrides("ALFA"), store.panel(own))

    assert arrange(service, (standard, "all_data"), (own, "trend")) == first
    assert (store.overrides("ALFA"), store.panel(own)) == stored
