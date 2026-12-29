import anyio

from mcp import Client

from fakes import operations_with, seeded_panels, tool_server
from solidus.panels.ports.facade import StoredPanel


def call(service, name: str, arguments: dict) -> dict:
    async def calling():
        async with Client(tool_server(operations_with(panels=service))) as client:
            result = await client.call_tool(name, arguments)
        assert not result.is_error
        return result.structured_content

    return anyio.run(calling)


def test_a_refused_panel_returns_every_reason():
    _, service = seeded_panels("ALFA")

    answer = call(service, "save_panel", {"ticker": "ALFA", "panel": {"key": "Sales", "type": "pie", "title": "S"}})

    assert answer["reasons"][0].startswith("pie is not a panel type")
    assert answer["reasons"][1].startswith("the key Sales must be")
    assert answer["error"] == "; ".join(answer["reasons"])


def test_a_panel_is_saved_read_and_removed_through_the_tools():
    _, service = seeded_panels("ALFA")
    panel = {"key": "sales", "type": "figure", "title": "Sales",
             "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]}

    saved = call(service, "save_panel", {"ticker": "ALFA", "panel": panel})
    data = call(service, "panel_data", {"ticker": "ALFA", "panel_id": saved["id"]})

    assert data["series"][0]["points"][0]["value"] == 5e6
    assert saved in call(service, "company_layout", {"ticker": "ALFA"})["panels"]
    assert call(service, "remove_panel", {"ticker": "ALFA", "panel_id": saved["id"]})["removed"] is True
    assert call(service, "panel_data", {"ticker": "ALFA", "panel_id": saved["id"]}) == {
        "error": f"no panel {saved['id']}"}


def test_the_tools_refuse_an_unknown_tab():
    _, service = seeded_panels("ALFA")
    panel = {"key": "sales", "type": "figure", "title": "Sales", "tab": "charts",
             "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]}

    saved = call(service, "save_panel", {"ticker": "ALFA", "panel": panel})
    moved = call(service, "arrange_layout", {"ticker": "ALFA", "panels": [{"panel_id": 1, "tab": "charts"}]})

    reason = "tab must be one of overview, growth-returns, cash-debt, sales-mix, statements, peers, insiders"
    assert saved["reasons"] == [reason]
    assert moved["reasons"] == [f"panel revenue_and_margins: {reason}"]


def test_arrange_layout_returns_every_reason():
    _, service = seeded_panels("ALFA")

    answer = call(service, "arrange_layout", {
        "ticker": "ALFA", "order": [999], "panels": [{"panel_id": 1, "title": "", "hidden": "yes"}], "reset": True})

    assert answer["reasons"] == ["panel revenue_and_margins: the title must have 1 to 80 characters",
                                 "panel revenue_and_margins: hidden must be true or false",
                                 "panel 999 is not on ALFA's page"]
    assert answer["error"] == "; ".join(answer["reasons"])


def test_an_arrangement_is_saved_through_the_tool():
    _, service = seeded_panels("ALFA")
    first, *rest = [each["id"] for each in call(service, "company_layout", {"ticker": "ALFA"})["panels"]]

    answer = call(service, "arrange_layout", {"ticker": "ALFA", "order": [*rest, first]})

    assert [each["id"] for each in answer["panels"]] == [*rest, first]


def test_save_layout_as_template_names_what_was_not_copied():
    store, service = seeded_panels("ALFA")
    store.put(StoredPanel(900, None, "ALFA", "stores", 900, "trend", "overview", {
        "type": "line", "title": "Stores",
        "series": [{"key": "a", "figure": {"source": "kpi", "name": "stores_opened"}}]}))

    answer = call(service, "save_layout_as_template", {"ticker": "ALFA", "name": "Retail"})

    assert answer["not_copied"] == [
        {"key": "stores", "title": "Stores", "reason": "Stores shows kpi stores_opened, which only ALFA has"}]
    assert "stores" not in [each["key"] for each in answer["panels"]]


def test_a_template_is_created_chosen_and_deleted_through_the_tools():
    _, service = seeded_panels("ALFA")

    created = call(service, "create_layout_template", {"name": "Retail", "copy_of": 1})
    number = created["id"]

    assert created["created"] is True
    assert call(service, "choose_layout_template", {"ticker": "ALFA", "template_id": number})["template"]["id"] == number
    assert call(service, "layout_template", {"template_id": number})["companies"] == ["ALFA"]
    assert call(service, "update_layout_template", {"template_id": number, "name": "Shops"})["name"] == "Shops"
    assert [each["name"] for each in call(service, "list_layout_templates", {})["templates"]] == ["Standard", "Shops"]
    assert call(service, "delete_layout_template", {"template_id": number})["companies_returned_to_default"] == ["ALFA"]
