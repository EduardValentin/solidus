from contextlib import closing
from datetime import UTC, datetime

import pytest

from fakes import InMemoryPanelStore, InMemoryStorage, seeded_panels
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import Company
from solidus.panels.ports.facade import PanelNotFound, PanelOverride, PanelRefused, StoredPanel
from solidus.panels.usecases.facade import PanelService, seed_standard_panels

STANDARD_REASON = ("Standard is the service's own template and cannot be renamed or deleted; "
                   "copy it under another name instead")


def service_over(store: InMemoryPanelStore, *loaded: str, known: tuple[str, ...] = ()) -> PanelService:
    storage = InMemoryStorage()
    with closing(storage.open()) as companies:
        for number, ticker in enumerate((*loaded, *known), 1):
            companies.register_company(Company(ticker, f"{number:010}", ticker, "1231"))
        for ticker in loaded:
            companies.mark_loaded(ticker, datetime(2026, 12, 6, tzinfo=UTC))
    return PanelService(store, storage, store_figure_sources, lambda company, spec: {},
                        lambda company, specs: {}, lambda reader, company: [])


@pytest.fixture
def store() -> InMemoryPanelStore:
    store = InMemoryPanelStore()
    seed_standard_panels(store)
    return store


@pytest.fixture
def service(store) -> PanelService:
    return service_over(store, "ALFA", "BRAV")


def listed(service: PanelService, limit: int = 50, offset: int = 0) -> dict:
    return service.list_layout_templates(limit=limit, offset=offset)


def names(service: PanelService) -> list[str]:
    return [each["name"] for each in listed(service)["templates"]]


def described(panels: list[dict]) -> list[dict]:
    return [{name: value for name, value in each.items() if name != "id"} for each in panels]


def reasons_of(call, **arguments) -> tuple[str, ...]:
    with pytest.raises(PanelRefused) as refused:
        call(**arguments)
    return refused.value.reasons


def test_creating_a_name_that_exists_changes_nothing(store, service):
    first = service.create_layout_template(name=" Retail ")

    again = service.create_layout_template(name="Retail", copy_of=store.default_template().id)
    unread = service.create_layout_template(name="Retail", copy_of=999)

    assert (first["name"], first["is_default"], first["panels"], first["created"]) == ("Retail", False, [], True)
    assert again == unread == first | {"created": False}
    assert names(service) == ["Standard", "Retail"]


def test_a_copy_holds_the_panels_of_its_source(store, service):
    standard = store.default_template().id

    copy = service.create_layout_template(name="Retail", copy_of=standard)

    source = service.layout_template(template_id=standard)
    assert described(copy["panels"]) == described(source["panels"])
    assert not {each["id"] for each in copy["panels"]} & {each["id"] for each in source["panels"]}
    assert service.layout_template(template_id=copy["id"]) == {
        name: value for name, value in copy.items() if name != "created"}


@pytest.mark.parametrize("name", ["", "  ", "a" * 61, None])
def test_a_name_has_1_to_60_characters(service, name):
    assert reasons_of(service.create_layout_template, name=name, copy_of=999) == (
        "the name must have 1 to 60 characters", "no layout template 999")
    assert names(service) == ["Standard"]


def test_a_copy_of_a_template_that_does_not_exist_is_not_found(service):
    with pytest.raises(PanelNotFound, match="^no layout template 999$"):
        service.create_layout_template(name="Retail", copy_of=999)
    assert names(service) == ["Standard"]


def test_a_template_with_a_broken_panel_is_not_copied(store, service):
    store.put(StoredPanel(900, store.default_template().id, None, "pie", 40, "trend", "overview", {"type": "pie", "title": "Pie"}))

    [reason] = reasons_of(service.create_layout_template, name="Retail", copy_of=store.default_template().id)

    assert reason.startswith("panel pie cannot be copied; replace it or remove it first: pie is not a panel type")
    assert names(service) == ["Standard"]


def test_a_template_answers_its_companies_grid_and_panels(store, service):
    answer = service.layout_template(template_id=store.default_template().id)

    assert (answer["name"], answer["is_default"], answer["companies"]) == ("Standard", True, ["ALFA", "BRAV"])
    assert answer["grid"] == {"columns": 12}
    shown = service.company_layout(ticker="ALFA", limit=200, offset=0)["panels"]
    assert answer["panels"] == [each | {"basis": None} for each in shown]


def test_a_template_is_renamed_and_keeping_its_name_changes_nothing(service):
    template = service.create_layout_template(name="Retail")["id"]

    renamed = service.update_layout_template(template_id=template, name=" Shops ")

    assert renamed["name"] == "Shops"
    assert service.update_layout_template(template_id=template, name="Shops") == renamed
    assert names(service) == ["Standard", "Shops"]


def test_a_name_another_template_has_is_refused(service):
    template = service.create_layout_template(name="Retail")["id"]
    service.create_layout_template(name="Banks")

    assert reasons_of(service.update_layout_template, template_id=template, name="Banks", is_default=True) == (
        "a layout template named Banks exists; choose another name",)
    assert not service.layout_template(template_id=template)["is_default"]


def test_marking_a_default_moves_the_companies_that_chose_none(store, service):
    standard = store.default_template().id
    template = service.create_layout_template(name="Retail")["id"]

    marked = service.update_layout_template(template_id=template, is_default=True)

    assert (marked["is_default"], marked["companies"]) == (True, ["ALFA", "BRAV"])
    assert service.update_layout_template(template_id=template, is_default=True) == marked
    earlier = service.update_layout_template(template_id=standard, is_default=False)
    assert (earlier["is_default"], earlier["companies"]) == (False, [])


def test_the_default_cannot_be_deleted(store, service):
    template = service.create_layout_template(name="Retail")["id"]
    service.update_layout_template(template_id=template, is_default=True)

    assert reasons_of(service.delete_layout_template, template_id=template) == (
        "Retail is the default layout template and cannot be deleted; mark another template as the default first",)
    assert store.template(template) is not None


def test_standard_cannot_be_renamed_or_deleted(store, service):
    standard = store.default_template().id

    assert reasons_of(service.update_layout_template, template_id=standard, name="Mine") == (STANDARD_REASON,)
    assert service.update_layout_template(template_id=standard, name="Standard")["name"] == "Standard"
    assert reasons_of(service.delete_layout_template, template_id=standard) == (
        STANDARD_REASON,
        "Standard is the default layout template and cannot be deleted; mark another template as the default first")
    store.make_default(store.create_template("Retail").id)
    assert reasons_of(service.delete_layout_template, template_id=standard) == (STANDARD_REASON,)


def test_the_last_default_cannot_be_unmarked(store, service):
    assert reasons_of(service.update_layout_template, template_id=store.default_template().id, name="Mine",
                      is_default=False) == (
        STANDARD_REASON,
        "a default layout template is needed; mark another template as the default instead of unmarking this one")
    assert store.default_template().name == "Standard"


def test_deleting_a_template_names_the_companies_that_return(store, service):
    template = service.create_layout_template(name="Retail", copy_of=store.default_template().id)["id"]
    store.follow_template("BRAV", template)

    first = service.delete_layout_template(template_id=template)

    assert first == {"template_id": template, "deleted": True, "companies_returned_to_default": ["BRAV"]}
    assert service.delete_layout_template(template_id=template) == first | {"companies_returned_to_default": []}
    assert store.template_of("BRAV") == store.default_template()


def test_the_list_counts_panels_and_followers(store):
    service = service_over(store, "ALFA", "BRAV", "CHAR", "DELT", known=("ECHO",))
    standard = store.default_template().id
    retail = service.create_layout_template(name="Retail")["id"]
    for company, template in (("ALFA", retail), ("BRAV", standard)):
        store.follow_template(company, template)

    assert listed(service) == {"templates": [
        {"id": standard, "name": "Standard", "is_default": True, "panels": 28, "companies": 3},
        {"id": retail, "name": "Retail", "is_default": False, "panels": 0, "companies": 1},
    ], "more": 0}

    store.make_default(retail)
    assert [each["companies"] for each in listed(service)["templates"]] == [1, 3]


@pytest.mark.parametrize("limit, offset, returned, more", [
    (1, 0, ["Standard"], 2), (0, -1, ["Standard"], 2), (2, 1, ["Retail", "Banks"], 0), (1000, 9, [], 0)])
def test_the_list_is_bounded_and_says_how_many_more(service, limit, offset, returned, more):
    for name in ("Retail", "Banks"):
        service.create_layout_template(name=name)

    answer = listed(service, limit, offset)

    assert ([each["name"] for each in answer["templates"]], answer["more"]) == (returned, more)


@pytest.mark.parametrize("call", [
    lambda service: service.layout_template(template_id=999),
    lambda service: service.update_layout_template(template_id=999, name=""),
    lambda service: service.choose_layout_template(ticker="ALFA", template_id=999),
])
def test_a_template_that_does_not_exist_is_not_found(service, call):
    with pytest.raises(PanelNotFound, match="^no layout template 999$"):
        call(service)


def page(service: PanelService, ticker: str = "ALFA") -> dict:
    return service.company_layout(ticker=ticker, limit=200, offset=0)


def keys(answer: dict) -> list[str]:
    return [each["key"] for each in answer["panels"]]


def ids(answer: dict) -> list[int]:
    return [each["id"] for each in answer["panels"]]


def own_panel(service: PanelService, ticker: str = "ALFA") -> dict:
    return service.save_panel(ticker=ticker, panel={"key": "own", "type": "built_table", "title": "Own",
                                                    "table": "income_statement"})


@pytest.fixture
def retail(store, service) -> dict:
    """A copy of Standard with its first three panels, chosen by no company."""
    copy = service.create_layout_template(name="Retail", copy_of=store.default_template().id)
    for panel_id in ids(copy)[3:]:
        store.delete_panel(panel_id)
    return service.layout_template(template_id=copy["id"])


def test_a_company_shows_the_panels_of_its_template_and_its_own(service, retail):
    own_panel(service)
    theirs = page(service, "BRAV")

    answer = service.choose_layout_template(ticker="alfa", template_id=retail["id"])

    assert answer == page(service)
    assert answer["template"] == {"id": retail["id"], "name": "Retail", "is_default": False}
    assert keys(answer) == [*keys(retail), "own"]
    assert service.layout_template(template_id=retail["id"])["companies"] == ["ALFA"]
    assert service.choose_layout_template(ticker="ALFA", template_id=retail["id"]) == answer
    assert page(service, "BRAV") == theirs


def test_choosing_the_default_follows_whatever_is_the_default_later(store, service, retail):
    standard = store.default_template().id
    service.choose_layout_template(ticker="ALFA", template_id=retail["id"])

    service.choose_layout_template(ticker="ALFA", template_id=standard)
    assert store.followers(standard) == store.followers(retail["id"]) == []

    service.update_layout_template(template_id=retail["id"], is_default=True)
    assert page(service)["template"]["name"] == "Retail"


def test_choosing_another_template_drops_overrides_of_the_old_one(store, service, retail):
    standard, inside = ids(page(service))[0], PanelOverride("ALFA", ids(retail)[0], None, "all_data")
    theirs = PanelOverride("BRAV", standard, None, None, "Sales")
    for override in (PanelOverride("ALFA", standard, 3, "trend", "Sales", True), inside, theirs):
        store.save_override(override)
    own = own_panel(service)

    service.choose_layout_template(ticker="ALFA", template_id=retail["id"])

    assert store.overrides("ALFA") == [inside]
    assert store.overrides("BRAV") == [theirs]
    assert own["id"] in ids(page(service))


def test_a_template_that_does_not_exist_leaves_the_company_as_it_was(store, service, retail):
    service.choose_layout_template(ticker="ALFA", template_id=retail["id"])

    with pytest.raises(PanelNotFound, match="^no layout template 999$"):
        service.choose_layout_template(ticker="ALFA", template_id=999)

    assert store.followers(retail["id"]) == ["ALFA"]


def test_a_company_that_is_not_loaded_chooses_no_template(service, retail):
    with pytest.raises(UnknownFigure, match="^NONE is not loaded$"):
        service.choose_layout_template(ticker="NONE", template_id=retail["id"])


def test_a_template_panel_a_company_lacks_figures_for_is_not_available():
    store, service = seeded_panels("ALFA")
    template = service.create_layout_template(name="Retail", copy_of=store.default_template().id)
    service.choose_layout_template(ticker="ALFA", template_id=template["id"])
    numbers = dict(zip(keys(template), ids(template), strict=True))

    missing, held = (service.panel_data(ticker="ALFA", panel_id=numbers[key], period_type="FY", limit=5)
                     for key in ("revenue_by_region", "tile_revenue"))

    assert (missing["unavailable"], held["unavailable"]) == ("not available for this company", None)
    assert held["series"][0]["points"][0]["value"] == 5e6


def test_arranging_a_template_changes_every_follower_and_no_override(store, service, retail):
    first, second, third = ids(retail)
    override = PanelOverride("BRAV", second, None, None, "Margin")
    for company in ("ALFA", "BRAV"):
        service.choose_layout_template(ticker=company, template_id=retail["id"])
    store.save_override(override)
    standard = service.layout_template(template_id=store.default_template().id)
    change = {"order": [third], "panels": [{"panel_id": first, "level": "all_data", "title": "Sales"},
                                           {"panel_id": second, "title": "Operating"}]}

    answer = service.update_layout_template(template_id=retail["id"], **change)

    assert ids(answer) == ids(page(service)) == ids(page(service, "BRAV")) == [third, first, second]
    assert [(each["level"], each["title"]) for each in page(service)["panels"][1:]] == [
        ("all_data", "Sales"), ("glance", "Operating")]
    assert page(service, "BRAV")["panels"][2]["title"] == "Margin"
    assert store.overrides("ALFA") == []
    assert store.overrides("BRAV") == [override]
    assert service.layout_template(template_id=store.default_template().id) == standard
    assert service.update_layout_template(template_id=retail["id"], **change) == answer


def test_a_panel_moved_to_a_tab_of_a_template_moves_for_its_followers_and_in_a_copy(service, retail):
    first, second, third = ids(retail)
    service.choose_layout_template(ticker="ALFA", template_id=retail["id"])
    service.arrange_layout(ticker="ALFA", panels=[{"panel_id": second, "tab": "peers"}])

    answer = service.update_layout_template(template_id=retail["id"], panels=[
        {"panel_id": first, "tab": "statements"}, {"panel_id": second, "tab": "insiders"}])

    assert [(each["id"], each["tab"]) for each in answer["panels"]] == [
        (third, "overview"), (first, "statements"), (second, "insiders")]
    assert {each["id"]: each["tab"] for each in page(service)["panels"]} == {
        third: "overview", first: "statements", second: "peers"}
    copy = service.create_layout_template(name="Shops", copy_of=retail["id"])
    assert [each["tab"] for each in copy["panels"]] == ["overview", "statements", "insiders"]


def test_every_reason_of_a_refused_template_change_is_listed(store, service, retail):
    first, second, third = ids(retail)
    elsewhere = ids(page(service))[0]
    first_key, second_key, _ = keys(retail)

    reasons = reasons_of(
        service.update_layout_template, template_id=retail["id"], name="Standard", is_default=True,
        order=[third, third, 999], panels=[
            {"panel_id": first, "level": "huge", "title": None}, {"panel_id": second, "hidden": False, "tab": "charts"},
            {"panel_id": elsewhere, "level": "trend"}, {"panel_id": first}])

    assert reasons == (
        "a layout template named Standard exists; choose another name",
        f"panel {first_key}: level must be one of glance, trend, all_data",
        f"panel {first_key}: the title must have 1 to 80 characters",
        f"panel {second_key}: tab must be one of overview, growth-returns, cash-debt, sales-mix, statements, peers, "
        "insiders",
        f"panel {second_key}: a template has no hidden panels; remove it with remove_panel",
        f"panel {elsewhere} is not in the layout template Retail",
        f"the same panel is named twice: {first}",
        f"the order names the same panel twice: {third}",
        "panel 999 is not in the layout template Retail",
    )
    assert service.layout_template(template_id=retail["id"]) == retail


def test_a_renamed_template_is_named_as_it_was_in_a_refusal(service, retail):
    assert reasons_of(service.update_layout_template, template_id=retail["id"], name="Shops", order=[999]) == (
        "panel 999 is not in the layout template Retail",)
    assert names(service) == ["Standard", "Retail"]
