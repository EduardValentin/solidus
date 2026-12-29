from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryPanelStore, InMemoryStorage
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import calling_run, Company, LineItemValue, RunCaller
from solidus.panels.ports.facade import PanelNotFound, PanelOverride, PanelRefused
from solidus.panels.usecases.facade import PanelService, seed_standard_panels
from solidus.panels.usecases.validation import described_template_panel


def series(source: str = "line_item", name: str = "revenue") -> dict:
    return {"key": name, "figure": {"source": source, "name": name}}


def payload(key: str = "sales", title: str = "Sales", **fields) -> dict:
    return {"key": key, "type": "line", "title": title, "series": [series()]} | fields


@pytest.fixture
def storage() -> InMemoryStorage:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        for ticker, cik in (("ALFA", "0000000001"), ("BRAV", "0000000002")):
            store.upsert_company(Company(ticker, cik, ticker, "1231"), datetime(2026, 12, 6, tzinfo=UTC))
            store.replace_values(ticker, [LineItemValue("revenue", "FY", 2026, None, date(2026, 12, 31), 5e6,
                                                        "resolved", None, "")])
    return storage


@pytest.fixture
def store() -> InMemoryPanelStore:
    return InMemoryPanelStore()


@pytest.fixture
def service(store, storage) -> PanelService:
    return PanelService(store, storage, store_figure_sources, lambda company, spec: {"name": spec},
                        lambda company, specs: {}, lambda reader, company: [])


def page(service: PanelService, ticker: str = "ALFA", limit: int = 100, offset: int = 0) -> dict:
    return service.company_layout(ticker=ticker, limit=limit, offset=offset)


def standard_panel(store: InMemoryPanelStore, key: str) -> int:
    return next(each.id for each in store.panels_of_template(store.default_template().id) if each.key == key)


def test_a_layout_names_its_template_and_grid(store, service):
    seed_standard_panels(store)

    answer = page(service, "alfa", limit=2, offset=1)

    assert answer["company"] == "ALFA"
    assert answer["template"] == {"id": store.default_template().id, "name": "Standard", "is_default": True}
    assert answer["grid"] == {"columns": 12}
    assert answer["latest_periods"] == {"FY": {"label": "FY2026", "period_end": "2026-12-31"}, "Q": None}
    assert [each["key"] for each in answer["panels"]] == ["tile_revenue", "tile_operating_margin"]
    assert (answer["more"], answer["hidden"], len(answer["defaults"])) == (25, [], 28)


@pytest.mark.parametrize("limit, offset, returned, more", [(0, -1, 1, 27), (1000, 33, 0, 0)])
def test_a_page_of_a_layout_is_bounded(store, service, limit, offset, returned, more):
    seed_standard_panels(store)

    answer = page(service, limit=limit, offset=offset)

    assert (len(answer["panels"]), answer["more"]) == (returned, more)


def test_saving_a_panel_twice_leaves_one(service):
    first = service.save_panel(ticker="alfa", panel=payload())
    second = service.save_panel(ticker="ALFA", panel=payload())

    assert first == second == page(service)["panels"][0]
    assert first["origin"] == "company"
    assert len(page(service)["panels"]) == 1


@pytest.mark.parametrize("panel_type, level", [("line", "trend"), ("figure", "glance")])
def test_a_new_panel_stands_last_at_its_types_default_level(store, service, panel_type, level):
    seed_standard_panels(store)
    service.save_panel(ticker="ALFA", panel=payload(key="earlier"))

    saved = service.save_panel(ticker="ALFA", panel=payload(type=panel_type))

    assert saved["level"] == level
    assert page(service)["panels"][-1] == saved


def test_saving_over_a_key_with_no_level_keeps_the_place_and_the_level(service):
    service.save_panel(ticker="ALFA", panel=payload(level="all_data"))
    service.save_panel(ticker="ALFA", panel=payload(key="later"))

    saved = service.save_panel(ticker="ALFA", panel=payload(title="Turnover"))

    assert (saved["title"], saved["level"]) == ("Turnover", "all_data")
    assert [each["key"] for each in page(service)["panels"]] == ["sales", "later"]


def test_an_answered_panel_can_be_sent_back(service):
    saved = service.save_panel(ticker="ALFA", panel=payload())

    assert service.save_panel(ticker="ALFA", panel=saved) == saved


def test_a_refused_panel_is_not_saved(service):
    with pytest.raises(PanelRefused, match="ALFA has no metric figure named nothing"):
        service.save_panel(ticker="ALFA", panel=payload(series=[series("metric", "nothing")]))

    assert page(service)["panels"] == []


def test_replacing_keeps_the_owner_the_key_and_the_level(service):
    saved = service.save_panel(ticker="ALFA", panel=payload(level="glance"))

    replaced = service.replace_panel(ticker="ALFA", panel_id=saved["id"],
                                     panel=payload(key="other", title="Turnover"))

    assert replaced == saved | {"title": "Turnover"}
    assert page(service)["panels"] == [replaced]


def test_replacing_a_template_panel_changes_it_for_every_company(store, service):
    seed_standard_panels(store)
    panel_id = standard_panel(store, "returns")

    replaced = service.replace_panel(ticker="ALFA", panel_id=panel_id, panel=payload(title="Turnover"))

    assert (replaced["key"], replaced["origin"], replaced["title"]) == ("returns", "template", "Turnover")
    assert "Turnover" in [each["title"] for each in page(service, "BRAV")["panels"]]


@pytest.fixture
def inside_a_run():
    token = calling_run.set(RunCaller(1, "single_agent"))
    yield
    calling_run.reset(token)


def test_a_run_cannot_change_a_template_panel(store, service, inside_a_run):
    seed_standard_panels(store)
    panel_id = standard_panel(store, "returns")
    before = page(service)["panels"]
    reason = f"panel {panel_id} belongs to the layout template Standard; a run changes only ALFA's own panels"

    calls = (lambda: service.replace_panel(ticker="alfa", panel_id=panel_id, panel=payload(title="Turnover")),
             lambda: service.remove_panel(ticker="alfa", panel_id=panel_id))
    for call in calls:
        with pytest.raises(PanelRefused) as refused:
            call()
        assert refused.value.reasons == (reason,)

    assert page(service)["panels"] == before


def test_the_owner_still_changes_a_template_panel(store, service):
    seed_standard_panels(store)
    panel_id = standard_panel(store, "returns")

    service.replace_panel(ticker="ALFA", panel_id=panel_id, panel=payload(title="Turnover"))
    removed = service.remove_panel(ticker="ALFA", panel_id=panel_id)

    assert removed == {"panel_id": panel_id, "removed": True}
    assert store.panel(panel_id) is None


def test_a_template_panel_may_not_be_given_a_company_figure(store, service):
    seed_standard_panels(store)

    with pytest.raises(PanelRefused, match="a template panel may name"):
        service.replace_panel(ticker="ALFA", panel_id=standard_panel(store, "returns"),
                              panel=payload(series=[series("breakdown", "segments/Europe")]))


def test_removing_twice_answers_the_same(service):
    saved = service.save_panel(ticker="ALFA", panel=payload())

    first = service.remove_panel(ticker="ALFA", panel_id=saved["id"])
    second = service.remove_panel(ticker="ALFA", panel_id=saved["id"])

    assert first == second == {"panel_id": saved["id"], "removed": True}
    assert page(service)["panels"] == []


def test_a_panel_on_another_page_is_refused(store, service):
    other = store.create_template("Other")
    elsewhere = store.save_template_panel(other.id, described_template_panel(
        payload(key="elsewhere", level="trend", tab="overview")), 1)
    theirs = service.save_panel(ticker="BRAV", panel=payload(key="theirs"))

    for panel_id in (elsewhere.id, theirs["id"]):
        calls = (
            lambda: service.remove_panel(ticker="ALFA", panel_id=panel_id),
            lambda: service.replace_panel(ticker="ALFA", panel_id=panel_id, panel=payload()),
            lambda: service.panel_data(ticker="ALFA", panel_id=panel_id, period_type="FY", limit=5),
        )
        for call in calls:
            with pytest.raises(PanelNotFound, match=f"^panel {panel_id} is not on ALFA's page$"):
                call()
        assert store.panel(panel_id) is not None


def test_a_missing_panel_is_not_found(service):
    with pytest.raises(PanelNotFound, match="^no panel 9$"):
        service.panel_data(ticker="ALFA", panel_id=9, period_type="FY", limit=5)
    with pytest.raises(PanelNotFound, match="^no panel 9$"):
        service.replace_panel(ticker="ALFA", panel_id=9, panel=payload())


def test_data_carries_the_title_a_company_gave_a_panel(store, service):
    seed_standard_panels(store)
    panel_id = standard_panel(store, "tile_revenue")
    store.save_override(PanelOverride("ALFA", panel_id, None, None, "Sales", False))

    answer = service.panel_data(ticker="alfa", panel_id=panel_id, period_type="FY", limit=5)

    assert (answer["company"], answer["title"]) == ("ALFA", "Sales")
    assert answer["series"][0]["points"][0]["value"] == 5e6


@pytest.mark.parametrize("call", [
    lambda service: service.company_layout(ticker="NONE", limit=5, offset=0),
    lambda service: service.panel_data(ticker="NONE", panel_id=1, period_type="FY", limit=5),
    lambda service: service.save_panel(ticker="NONE", panel=payload()),
    lambda service: service.replace_panel(ticker="NONE", panel_id=1, panel=payload()),
    lambda service: service.remove_panel(ticker="NONE", panel_id=1),
])
def test_a_company_that_is_not_loaded_is_refused(service, call):
    with pytest.raises(UnknownFigure, match="^NONE is not loaded$"):
        call(service)
