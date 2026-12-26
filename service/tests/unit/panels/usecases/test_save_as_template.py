import pytest

from fakes import InMemoryPanelStore, seeded_panels
from solidus.panels.ports.facade import PanelRefused, StoredPanel
from solidus.panels.usecases.facade import PanelService


@pytest.fixture
def panels() -> tuple[InMemoryPanelStore, PanelService]:
    return seeded_panels("ALFA")


def shown(service: PanelService) -> list[dict]:
    return service.company_layout(ticker="ALFA", limit=200, offset=0)["panels"]


def as_copied(layout: list[dict]) -> list[tuple]:
    return [(each["key"], each["title"], each["level"], each["tab"], each["type"], each["series"]) for each in layout]


def put_own(store: InMemoryPanelStore, number: int, key: str, description: dict) -> None:
    """Stored directly: the company lacks some of the figures a test needs, and saving would refuse them."""
    store.put(StoredPanel(number, None, "ALFA", key, number, "trend", "sales-mix", description))


def chart(title: str, source: str, name: str) -> dict:
    return {"type": "line", "title": title, "series": [{"key": "a", "figure": {"source": source, "name": name}}]}


def test_the_page_is_copied_as_shown(panels):
    store, service = panels
    standard = store.default_template()
    first, second = (each["id"] for each in shown(service)[:2])
    put_own(store, 900, shown(service)[0]["key"], chart("Own sales", "line_item", "revenue"))
    put_own(store, 901, "own_formula", {"type": "line", "title": "Twice", "series": [
        {"key": "a", "label": "Twice", "unit": "USD", "formula": "r * 2",
         "inputs": {"r": {"source": "line_item", "name": "revenue"}}}]})
    service.arrange_layout(ticker="ALFA", order=[900, second, first],
                           panels=[{"panel_id": first, "level": "all_data", "title": "Sales", "tab": "statements"}])
    page = shown(service)

    answer = service.save_layout_as_template(ticker="alfa", name=" Retail ")

    copied = as_copied(answer["panels"])
    repeated = page[0]["key"]
    assert (answer["name"], answer["is_default"], answer["companies"], answer["not_copied"]) == (
        "Retail", False, [], [])
    assert [each[1:] for each in copied] == [each[1:] for each in as_copied(page)]
    assert [each[0] for each in copied] == [
        f"{repeated}_2" if number and each["key"] == repeated else each["key"]
        for number, each in enumerate(page)]
    assert [each.place for each in store.panels_of_template(answer["id"])] == list(range(1, len(page) + 1))
    assert store.template_of("ALFA") == standard
    assert shown(service) == page


def test_hidden_panels_are_left_out(panels):
    _, service = panels
    hidden = shown(service)[1]
    service.arrange_layout(ticker="ALFA", panels=[{"panel_id": hidden["id"], "hidden": True}])

    answer = service.save_layout_as_template(ticker="ALFA", name="Retail")

    assert [each["key"] for each in answer["panels"]] == [each["key"] for each in shown(service)]
    assert hidden["key"] not in [each["key"] for each in answer["panels"]]
    assert answer["not_copied"] == []


def test_a_panel_over_a_company_only_figure_is_not_copied_and_is_named(panels):
    store, service = panels
    kept = [each["key"] for each in shown(service)]
    put_own(store, 900, "stores", chart("Stores", "kpi", "stores_opened"))
    put_own(store, 901, "guidance", chart("Guidance", "text_figure", "guided_revenue"))
    put_own(store, 902, "base_case", chart("Base case", "projection", "base/revenue"))
    put_own(store, 903, "america", {"type": "line", "title": "America", "series": [
        {"key": "a", "label": "Share", "unit": "percent", "formula": "m / r",
         "inputs": {"r": {"source": "line_item", "name": "revenue"},
                    "m": {"source": "breakdown", "name": "segments/North America"}}},
        {"key": "b", "figure": {"source": "kpi", "name": "stores_opened"}}]})
    put_own(store, 904, "pie", {"type": "pie", "title": "Pie"})

    answer = service.save_layout_as_template(ticker="ALFA", name="Retail")

    *company_only, broken = answer["not_copied"]
    assert company_only == [
        {"key": "stores", "title": "Stores", "reason": "Stores shows kpi stores_opened, which only ALFA has"},
        {"key": "guidance", "title": "Guidance",
         "reason": "Guidance shows text_figure guided_revenue, which only ALFA has"},
        {"key": "base_case", "title": "Base case",
         "reason": "Base case shows projection base/revenue, which only ALFA has"},
        {"key": "america", "title": "America",
         "reason": "America shows breakdown segments/North America, which only ALFA has"},
    ]
    assert broken == {"key": "pie", "title": "Pie", "reason": shown(service)[-1]["broken"]}
    assert [each["key"] for each in answer["panels"]] == kept


def test_every_member_of_a_breakdown_is_copied(panels):
    store, service = panels
    put_own(store, 900, "by_segment", chart("By segment", "breakdown", "segments/*"))

    answer = service.save_layout_as_template(ticker="ALFA", name="Retail")

    assert answer["panels"][-1]["key"] == "by_segment"
    assert answer["not_copied"] == []


@pytest.mark.parametrize("name, reason", [
    (" Standard ", "a layout template named Standard exists; choose another name"),
    ("  ", "the name must have 1 to 60 characters"),
    ("a" * 61, "the name must have 1 to 60 characters"),
])
def test_a_name_that_exists_is_refused(panels, name, reason):
    store, service = panels
    before = store.templates(), store.panels_of_template(store.default_template().id)

    with pytest.raises(PanelRefused) as refused:
        service.save_layout_as_template(ticker="ALFA", name=name)

    assert refused.value.reasons == (reason,)
    assert (store.templates(), store.panels_of_template(store.default_template().id)) == before
