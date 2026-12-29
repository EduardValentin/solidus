import pytest

from fakes import InMemoryPanelStore, seeded_panels
from solidus.panels.ports.facade import PanelDescription, PanelOverride, PanelRefused
from solidus.panels.usecases.facade import PanelService


def layout(service: PanelService, ticker: str = "ALFA") -> dict:
    return service.company_layout(ticker=ticker, limit=200, offset=0)


def shown(service: PanelService, key: str, ticker: str = "ALFA") -> dict:
    return next(each for each in layout(service, ticker)["panels"] if each["key"] == key)


def arrange(service: PanelService, *entries: tuple[object, object]) -> dict:
    return service.arrange_layout(
        ticker="ALFA", panels=[{"panel_id": panel_id, "level": level} for panel_id, level in entries])


def change(service: PanelService, panel_id: int, **fields) -> dict:
    return service.arrange_layout(ticker="ALFA", panels=[{"panel_id": panel_id} | fields])


def ids(service: PanelService, ticker: str = "ALFA") -> list[int]:
    return [each["id"] for each in layout(service, ticker)["panels"]]


def gained_by_the_template(store: InMemoryPanelStore) -> int:
    return store.save_template_panel(store.default_template().id,
                                     PanelDescription("gained", "line", "Gained", "trend", tab="overview"), 1).id


def stored(store: InMemoryPanelStore) -> tuple:
    return store.overrides("ALFA"), store.panels_of_company("ALFA")


def reasons_of(service: PanelService, **arrangement) -> tuple[str, ...]:
    with pytest.raises(PanelRefused) as refused:
        service.arrange_layout(ticker="ALFA", **arrangement)
    return refused.value.reasons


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


def test_an_entry_with_only_a_panel_changes_nothing():
    store, service = seeded_panels("ALFA")
    before = layout(service)

    assert change(service, shown(service, "returns")["id"]) == before
    assert store.overrides("ALFA") == []


def test_the_same_call_twice_changes_nothing_further():
    store, service = seeded_panels("ALFA")
    own, standard = own_panel(service)["id"], shown(service, "returns")["id"]

    first = arrange(service, (standard, "all_data"), (own, "trend"))
    kept = stored(store)

    assert arrange(service, (standard, "all_data"), (own, "trend")) == first
    assert stored(store) == kept


def test_an_order_is_saved_for_one_company():
    store, service = seeded_panels("ALFA", "BRAV")
    own = own_panel(service)["id"]
    theirs = layout(service, "BRAV")
    template = store.panels_of_template(store.default_template().id)
    order = [own, *reversed([each.id for each in template])]

    answer = service.arrange_layout(ticker="ALFA", order=order)

    assert [each["id"] for each in answer["panels"]] == ids(service) == order
    assert layout(service, "BRAV") == theirs
    assert store.panels_of_template(store.default_template().id) == template
    assert store.panel(own).place == 1


def test_panels_left_out_of_the_order_follow():
    _, service = seeded_panels("ALFA")
    own = own_panel(service)["id"]
    first, second, third, *rest = ids(service)

    service.arrange_layout(ticker="ALFA", order=[third, own])
    assert ids(service) == [third, own, first, second, *rest[:-1]]

    service.arrange_layout(ticker="ALFA", order=[second])
    assert ids(service) == [second, third, own, first, *rest[:-1]]


def test_a_template_panel_added_later_stands_after_an_arranged_page():
    store, service = seeded_panels("ALFA")
    own = own_panel(service)["id"]
    order = [own, *(each for each in ids(service) if each != own)]
    service.arrange_layout(ticker="ALFA", order=order)

    gained = gained_by_the_template(store)

    assert ids(service) == [*order, gained]


def test_hiding_then_restoring_a_template_panel():
    _, service = seeded_panels("ALFA", "BRAV")
    before, theirs = ids(service), ids(service, "BRAV")
    first = before[0]
    title = layout(service)["panels"][0]["title"]

    hidden = change(service, first, hidden=True)
    assert hidden["hidden"] == [{"id": first, "key": "revenue_and_margins", "title": title, "level": "trend", "tab": "overview"}]
    assert ids(service) == before[1:]
    assert ids(service, "BRAV") == theirs

    assert change(service, first, hidden=False)["hidden"] == []
    assert ids(service) == before


def test_a_panel_restored_on_an_arranged_page_stands_after_it():
    store, service = seeded_panels("ALFA")
    first, *rest = ids(service)
    service.arrange_layout(ticker="ALFA", order=[first, *rest])

    change(service, first, hidden=True)
    assert store.overrides("ALFA")[0] == PanelOverride("ALFA", first, None, None, None, True)
    change(service, first, hidden=False)

    assert ids(service) == [*rest, first]
    assert first not in {each.panel_id for each in store.overrides("ALFA")}


def test_an_order_places_a_restored_panel_and_clears_the_place_of_a_hidden_one():
    store, service = seeded_panels("ALFA")
    first, second, *rest = ids(service)
    store.save_override(PanelOverride("ALFA", first, 7, None, None, True))
    store.save_override(PanelOverride("ALFA", second, 8, None, None, True))

    service.arrange_layout(ticker="ALFA", order=[*rest, first], panels=[{"panel_id": first, "hidden": False}])

    assert ids(service) == [*rest, first]
    assert PanelOverride("ALFA", second, None, None, None, True) in store.overrides("ALFA")


def test_a_title_is_saved_for_one_company():
    store, service = seeded_panels("ALFA", "BRAV")
    own, returns = own_panel(service)["id"], shown(service, "returns")["id"]
    theirs = layout(service, "BRAV")

    change(service, returns, title="Payback")
    change(service, own, title="Turnover")

    assert shown(service, "returns")["title"] == "Payback"
    assert shown(service, "sales")["title"] == "Turnover"
    assert store.overrides("ALFA") == [PanelOverride("ALFA", returns, None, None, "Payback", False)]
    assert layout(service, "BRAV") == theirs


def test_a_null_title_returns_the_templates_title():
    store, service = seeded_panels("ALFA")
    before = shown(service, "returns")
    change(service, before["id"], title="Payback")

    change(service, before["id"], title=None)

    assert shown(service, "returns") == before
    assert store.overrides("ALFA") == []


def test_a_null_level_returns_the_default_level():
    store, service = seeded_panels("ALFA")
    own, returns = own_panel(service)["id"], shown(service, "returns")["id"]
    arrange(service, (own, "all_data"), (returns, "all_data"))

    arrange(service, (own, None), (returns, None))

    assert (shown(service, "sales")["level"], shown(service, "returns")["level"]) == ("glance", "trend")
    assert store.overrides("ALFA") == []


def test_reset_restores_order_and_levels_and_keeps_titles_and_hidden_panels():
    store, service = seeded_panels("ALFA")
    own, later = own_panel(service)["id"], own_panel(service, "later")["id"]
    first, second, *rest = ids(service)
    defaults = layout(service)["defaults"]
    service.arrange_layout(ticker="ALFA", order=[later, own, *reversed(rest[:-2]), second, first], panels=[
        {"panel_id": own, "level": "all_data", "title": "Turnover"},
        {"panel_id": second, "level": "all_data", "title": "Margin"}])
    change(service, first, hidden=True, level="all_data")

    answer = service.arrange_layout(ticker="ALFA", reset=True)

    assert ids(service) == [second, *rest[:-2], later, own]
    assert {each["id"]: each["level"] for each in (*answer["panels"], *answer["hidden"])} == {
        each["id"]: each["level"] for each in defaults}
    assert (shown(service, "sales")["title"], answer["panels"][0]["title"]) == ("Turnover", "Margin")
    assert store.overrides("ALFA") == [PanelOverride("ALFA", first, None, None, None, True),
                                       PanelOverride("ALFA", second, None, None, "Margin", False)]


def test_a_reset_with_an_order_applies_the_order():
    _, service = seeded_panels("ALFA")
    first, second, third, *rest = ids(service)
    service.arrange_layout(ticker="ALFA", order=list(reversed(ids(service))),
                           panels=[{"panel_id": second, "level": "all_data"}])

    answer = service.arrange_layout(ticker="ALFA", reset=True, order=[third],
                                    panels=[{"panel_id": first, "level": "trend"}])

    assert ids(service) == [third, first, second, *rest]
    levels = {each["id"]: each["level"] for each in answer["panels"]}
    assert (levels[first], levels[second]) == ("trend", "glance")


def test_every_reason_of_a_refused_arrangement_is_listed():
    store, service = seeded_panels("ALFA")
    own, returns = own_panel(service)["id"], shown(service, "returns")["id"]
    per_share, cash = shown(service, "per_share")["id"], shown(service, "cash_spent")["id"]
    change(service, cash, hidden=True)
    before = stored(store)

    reasons = reasons_of(service, reset=True, order=[returns, returns, 999, True, cash], panels=[
        {"panel_id": returns, "level": "huge", "title": " "},
        {"panel_id": per_share, "title": "a" * 81, "hidden": None},
        {"panel_id": own, "title": None, "hidden": True},
        {"panel_id": 998}])

    assert reasons == (
        "panel returns: level must be one of glance, trend, all_data",
        "panel returns: the title must have 1 to 80 characters",
        "panel per_share: the title must have 1 to 80 characters",
        "panel per_share: hidden must be true or false",
        "panel sales: the title must have 1 to 80 characters",
        "panel sales belongs to ALFA alone and cannot be hidden; remove it with remove_panel",
        "panel 998 is not on ALFA's page",
        f"the order names the same panel twice: {returns}",
        "panel 999 is not on ALFA's page",
        "panel True is not on ALFA's page",
        "the order names the hidden panel cash_spent; restore it in the same call or leave it out",
    )
    assert stored(store) == before


def test_an_order_may_not_name_a_panel_hidden_in_the_same_call():
    _, service = seeded_panels("ALFA")
    first = ids(service)[0]

    assert reasons_of(service, order=[first], panels=[{"panel_id": first, "hidden": True}]) == (
        "the order names the hidden panel revenue_and_margins; restore it in the same call or leave it out",)


def test_a_refused_title_does_not_hide_that_the_panel_was_restored():
    _, service = seeded_panels("ALFA")
    first = ids(service)[0]
    change(service, first, hidden=True)

    assert reasons_of(service, order=[first], panels=[{"panel_id": first, "hidden": False, "title": ""}]) == (
        "panel revenue_and_margins: the title must have 1 to 80 characters",)


def test_an_own_panel_that_is_not_hidden_may_be_said_so():
    store, service = seeded_panels("ALFA")
    own = own_panel(service)["id"]
    before = stored(store)

    change(service, own, hidden=False)

    assert stored(store) == before


@pytest.mark.parametrize("reset", [False, True])
def test_the_same_arrangement_twice_changes_nothing_further(reset):
    store, service = seeded_panels("ALFA")
    own, later = own_panel(service)["id"], own_panel(service, "later")["id"]
    first, second, third, *_ = ids(service)
    arrangement = {"reset": reset, "order": [third, later], "panels": [
        {"panel_id": first, "hidden": True}, {"panel_id": second, "title": "Margin", "level": "trend"},
        {"panel_id": own, "title": "Turnover", "level": None}]}

    answer = service.arrange_layout(ticker="ALFA", **arrangement)
    kept = stored(store)

    assert service.arrange_layout(ticker="ALFA", **arrangement) == answer
    assert stored(store) == kept
