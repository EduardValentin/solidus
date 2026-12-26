import pytest

from fakes import seeded_panels
from solidus.panels.ports.facade import PanelRefused
from solidus.panels.usecases.facade import PanelService

UNKNOWN_TAB = ("tab must be one of overview, growth-returns, cash-debt, sales-mix, statements, peers, insiders")


def layout(service: PanelService) -> dict:
    return service.company_layout(ticker="ALFA", limit=200, offset=0)


def shown(service: PanelService, key: str) -> dict:
    return next(each for each in layout(service)["panels"] if each["key"] == key)


def on_tab(service: PanelService, tab: str) -> list[str]:
    return [each["key"] for each in layout(service)["panels"] if each["tab"] == tab]


def change(service: PanelService, key: str, **fields) -> dict:
    return service.arrange_layout(ticker="ALFA", panels=[{"panel_id": shown(service, key)["id"]} | fields])


def sales(**fields) -> dict:
    return {"key": "sales", "type": "figure", "title": "Sales",
            "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]} | fields


def test_the_layout_names_the_seven_tabs_in_order():
    _, service = seeded_panels("ALFA")

    assert [(each["key"], each["label"]) for each in layout(service)["tabs"]] == [
        ("overview", "Overview"), ("growth-returns", "Growth & returns"), ("cash-debt", "Cash & debt"),
        ("sales-mix", "Sales mix"), ("statements", "Statements"), ("peers", "Peers"), ("insiders", "Insiders")]


def test_the_standard_panels_stand_on_their_tabs_in_reading_order():
    _, service = seeded_panels("ALFA")

    assert {each["key"]: on_tab(service, each["key"]) for each in layout(service)["tabs"]} == {
        "overview": ["tile_revenue", "tile_operating_margin", "tile_roic", "tile_fcf", "revenue_and_margins",
                     "latest_quarter"],
        "growth-returns": ["growth", "returns", "per_share", "returns_table", "compound_growth"],
        "cash-debt": ["debt", "free_cash_flow", "cash_spent", "cash_spent_table"],
        "sales-mix": ["revenue_by_segment", "revenue_by_product", "revenue_by_channel", "revenue_by_region"],
        "statements": ["income_statement", "balance_sheet", "cash_flow", "quarterly_results",
                       "income_statement_as_presented", "balance_sheet_as_presented", "cash_flow_as_presented"],
        "peers": ["peer_growth", "peer_margins", "peer_returns"],
        "insiders": ["insider_transactions"],
    }


def test_a_new_panel_without_a_tab_goes_to_overview():
    _, service = seeded_panels("ALFA")

    assert service.save_panel(ticker="ALFA", panel=sales())["tab"] == "overview"


def test_saving_or_replacing_a_panel_without_a_tab_keeps_it():
    _, service = seeded_panels("ALFA")
    saved = service.save_panel(ticker="ALFA", panel=sales(tab="peers"))

    again = service.save_panel(ticker="ALFA", panel=sales(title="Turnover"))
    replaced = service.replace_panel(ticker="ALFA", panel_id=saved["id"], panel=sales(title="Net"))

    assert (saved["tab"], again["tab"], replaced["tab"]) == ("peers",) * 3


def test_an_unknown_tab_refuses_a_panel():
    _, service = seeded_panels("ALFA")

    with pytest.raises(PanelRefused) as refused:
        service.save_panel(ticker="ALFA", panel=sales(tab="charts"))

    assert refused.value.reasons == (UNKNOWN_TAB,)


def test_an_unknown_tab_refuses_an_arrangement():
    store, service = seeded_panels("ALFA")

    with pytest.raises(PanelRefused) as refused:
        change(service, "returns", tab="charts")

    assert refused.value.reasons == (f"panel returns: {UNKNOWN_TAB}",)
    assert store.overrides("ALFA") == []


def test_a_panel_that_changes_tab_stands_last():
    _, service = seeded_panels("ALFA")
    before = [each["key"] for each in layout(service)["panels"]]

    change(service, "returns", tab="overview")

    assert [each["key"] for each in layout(service)["panels"]] == [
        *(key for key in before if key != "returns"), "returns"]
    assert on_tab(service, "overview")[-1] == "returns"


def test_an_order_places_a_panel_that_changes_tab():
    _, service = seeded_panels("ALFA")
    first, moved = shown(service, "tile_revenue")["id"], shown(service, "returns")["id"]

    service.arrange_layout(ticker="ALFA", order=[moved, first], panels=[{"panel_id": moved, "tab": "overview"}])

    assert on_tab(service, "overview")[:2] == ["returns", "tile_revenue"]


def test_naming_the_tab_a_panel_is_on_moves_nothing():
    _, service = seeded_panels("ALFA")
    before = [each["key"] for each in layout(service)["panels"]]

    change(service, "returns", tab="growth-returns")

    assert [each["key"] for each in layout(service)["panels"]] == before


def test_a_null_tab_returns_to_the_default():
    store, service = seeded_panels("ALFA")
    change(service, "returns", tab="overview")

    change(service, "returns", tab=None)

    assert shown(service, "returns")["tab"] == "growth-returns"
    assert [each.tab for each in store.overrides("ALFA") if each.tab] == []


def test_the_defaults_and_the_hidden_panels_carry_their_tab():
    _, service = seeded_panels("ALFA")
    panel_id = shown(service, "returns")["id"]

    answer = change(service, "returns", tab="peers", hidden=True)

    assert [each["tab"] for each in answer["hidden"]] == ["peers"]
    assert next(each["tab"] for each in answer["defaults"] if each["id"] == panel_id) == "growth-returns"


def test_a_reset_returns_every_panel_to_its_tab_and_its_own_panel_to_overview():
    _, service = seeded_panels("ALFA")
    before = [(each["key"], each["tab"]) for each in layout(service)["panels"]]
    service.save_panel(ticker="ALFA", panel=sales(tab="peers"))
    change(service, "returns", tab="overview")

    service.arrange_layout(ticker="ALFA", reset=True)

    assert [(each["key"], each["tab"]) for each in layout(service)["panels"]] == [*before, ("sales", "overview")]


def test_an_own_panel_changes_tab_in_its_row():
    store, service = seeded_panels("ALFA")
    saved = service.save_panel(ticker="ALFA", panel=sales())

    change(service, "sales", tab="insiders")

    assert store.panel(saved["id"]).tab == "insiders"
    assert shown(service, "sales")["tab"] == "insiders"
